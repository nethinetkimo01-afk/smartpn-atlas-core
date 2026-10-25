# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 14 批(第 196~210 條)量測工具。沿用第 13 批那支的沙盒站 / 量表複本 / 重灌母體。

本批:10_SPEC 36-12-6 / 36-12-7 / 36-13-1 / 36-14 / 36-15 / 37-1 / 37-8-2~4 / 38-3-1-b(兩條)/ 39-2 / 第 40 部 / 40-2a / 40-3。
分段:api(不開瀏覽器)/ ui40(類 4)/ gate6(類 4);每段一份落檔 `b14_<段>.json`(在 BOX)。
母體 = 第 13 批 seed 段在沙盒照 32-2 重灌的那一份(`b13_state.json` 的 seed_db;C879-STD / NOMERGE 兩顆);
真合併群一律用 5140 複本裡的真資料,只記 id 與數字。不截圖。5140 真庫只讀、每段開場收尾各量一次 sha。
"""
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402

BOX, TOOLS, TOOLS_OUT, LIVE = P13.BOX, P13.TOOLS, P13.TOOLS_OUT, P13.LIVE
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv

P13.PATCH.update({
    '_c899_addrow.py': [
        ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
        ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B13_PW']"),
        ("DB = os.path.join('D:', os.sep, 'smartpn-station', 'station.db')", "DB = os.environ['B13_DB']"),
        ("OUT = os.path.join(DC, 'DC', '3_過程', 'C899_新增與刪除_實得_20260904.json')", "OUT = os.path.join(os.environ['B13_OUT'], 'C899_新增與刪除_實得_20260904.json')"),
        ("SHOT = os.path.join(DC, 'DC', '3_過程', '劇本證據', 'shots_20260904_C899')", "SHOT = os.path.join(os.environ['B13_OUT'], 'noshot')"),
        ("MODEL_ID = 4\n", "MODEL_ID = int(os.environ['B13_MID'])\n"),
        ("STAGE_ID = 7\n", "STAGE_ID = int(os.environ['B13_SID'])\n"),
        ("    os.makedirs(SHOT, exist_ok=True)\n    p = os.path.join(SHOT, name + '.png')\n    pg.screenshot(path=p, full_page=True, timeout=20000)\n"
         "    h = hashlib.sha256(open(p, 'rb').read()).hexdigest()\n    shots.append({'檔': name + '.png', 'bytes': os.path.getsize(p), 'sha256': h})\n    return h\n",
         "    return None  # b14:不截圖\n"),
    ],
    '_c898_pages.py': [
        ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B13_BASE']"),
        ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B13_PW']"),
        ("DB = os.path.join('D:', os.sep, 'smartpn-station', 'station.db')", "DB = os.environ['B13_DB']"),
    ],
    '_c1185_gate6.py': [
        ("DC3 = os.path.dirname(HERE)", "DC3 = os.environ['B13_OUT']"),
        ("DB = os.path.join('D:', os.sep, 'smartpn-station', 'station.db')", "DB = os.environ['B13_DB']"),
    ],
    '_c958_scan.py': [
        ("OUT = 'D:/smartpn-datacenter/DC/3_過程/C958_寫入口母體_實得.json'", "import os\nOUT = os.path.join(os.environ['B13_OUT'], 'C958_寫入口母體_實得.json')"),
    ],
})


def env_in(srv):
    os.environ.update(P13.tool_env(srv))
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)


def import_db(srv):
    """產品 database.py(沙盒樹那一份)在本行程內 import,指沙盒庫。"""
    os.environ['ATLAS_DB'] = srv.db
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    fb = os.path.join(srv.root, 'flask_backend')
    if fb not in sys.path:
        sys.path.insert(0, fb)
    import database
    return database


def tables_with_eolr(db):
    out = []
    for t in [r['name'] for r in q(db, "SELECT name FROM sqlite_master WHERE type='table'")]:
        cols = [r['name'] for r in q(db, 'PRAGMA table_info("%s")' % t)]
        if 'eolr' in cols:
            out.append(t)
    return out


def count_eolr(db, val, ts):
    return {t: one(db, 'SELECT COUNT(*) FROM "%s" WHERE eolr=?' % t, val) for t in ts}


# ══ 段 1 · api ══════════════════════════════════════════════════════════════
def seg_api():
    P13.seg_banner(1, 3, 'api')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    srv = Srv(stt['root'], 5985, 'b14api', src=stt['seed_db'])
    try:
        db = srv.db
        env_in(srv)
        std, nm = stt['std'], stt['nm']
        mgr = Client(srv, 'manager')
        ed_id = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = [mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': ed_id})[0] for m in (std[0], nm[0])]
        ed = Client(srv, 'editor')
        # ── 37-8-4 / 37-8-2 / 37-8-3 ②:單筆 PUT 與整批 POST 各打一次 ───────────
        ts = tables_with_eolr(db)
        out['有 eolr 欄的表'] = ts
        before = {v: count_eolr(db, v, ts) for v in (999, 190)}
        row = q(db, "SELECT seq, actual_operators FROM model_ie_process WHERE stage_id=? AND segment='cutting' AND zone='裁斷機' ORDER BY seq LIMIT 1", nm[1])[0]
        ra0 = q(db, "SELECT ra.eolr, ra.actual_operators FROM model_ie_row_actual ra JOIN model_ie_process p ON p.id=ra.row_id "
                    "WHERE p.stage_id=? AND p.zone='裁斷機' AND p.seq=? ORDER BY ra.eolr", nm[1], row['seq'])
        res = {}
        snap_after_bad = None
        for e in (999, 190, 60, 120):
            if e == 60:
                snap_after_bad = q(db, "SELECT ra.eolr, ra.actual_operators FROM model_ie_row_actual ra JOIN model_ie_process p ON p.id=ra.row_id "
                                       "WHERE p.stage_id=? AND p.zone='裁斷機' AND p.seq=? ORDER BY ra.eolr", nm[1], row['seq'])
            body = {'eolr': e, 'segment': 'cutting', 'zone': '裁斷機', 'seq': row['seq'], 'stage_id': nm[1], 'actual_operators': 1.5 if e in (60, 120) else 7.25}
            st1, j1 = ed.call('PUT', '/api/model/%d/ie_row' % nm[0], body)
            st2, j2 = ed.call('POST', '/api/model/%d/ie_rows' % nm[0],
                              {'eolr': e, 'segment': 'cutting', 'stage_id': nm[1],
                               'rows': [{'eolr': e, 'segment': 'cutting', 'zone': '裁斷機', 'seq': row['seq'], 'actual_operators': 1.75 if e in (60, 120) else 7.5}]})
            res[e] = {'單筆 PUT ie_row': {'http': st1, 'ok': j1.get('ok'), 'error': str(j1.get('error'))[:160], '訊息含實得值': str(e) in str(j1.get('error'))},
                      '整批 POST ie_rows': {'http': st2, 'ok': j2.get('ok'), 'error': str(j2.get('error'))[:160], '訊息含實得值': str(e) in str(j2.get('error'))}}
        out['37-8-4 寫入'] = res
        out['37-8-4 前後 eolr=999 / 190 列數'] = {'前': before, '後': {v: count_eolr(db, v, ts) for v in (999, 190)}}
        out['37-8-2 ② 那一道 model_ie_row_actual(前 / 999 與 190 被擋之後 / 對照組寫完)'] = {'前': ra0, '999 與 190 被擋之後': snap_after_bad, '對照組寫完':q(db, "SELECT ra.eolr, ra.actual_operators FROM model_ie_row_actual ra JOIN model_ie_process p ON p.id=ra.row_id "
                                                                                   "WHERE p.stage_id=? AND p.zone='裁斷機' AND p.seq=? ORDER BY ra.eolr", nm[1], row['seq'])}
        D = import_db(srv)
        stf_rows = q(db, "SELECT zone, seq, row_eolr FROM model_ie_process WHERE stage_id=? AND zone IN ('成型UV','打粗','水洗','照射','貼底') ORDER BY zone, seq", nm[1])
        out['37-8-4 #4 製程層'] = {'mp_divisor(120,stf)': D.mp_divisor(120, 'stf'), '3600/190': 3600.0 / 190, 'STF_EOLR': D.STF_EOLR,
                                 'ROW_EOLR_DEFAULT': D.ROW_EOLR_DEFAULT, 'MODEL_EOLR': list(D.MODEL_EOLR),
                                 'STF 各道 row_eolr(分區 → 值的分布)': {z: {str(v): sum(1 for r in stf_rows if r['zone'] == z and r['row_eolr'] == v)
                                                                       for v in set(r['row_eolr'] for r in stf_rows if r['zone'] == z)}
                                                                   for z in sorted(set(r['zone'] for r in stf_rows))},
                                 'STF 道數': len(stf_rows),
                                 'STF 分區': sorted(set(r['zone'] for r in stf_rows))}
        # 37-8-3 ③:把判準下到共用那一支 _coerce_eolr ⇒ STF 段要當場算爆(行程內換,磁碟 0 位元)
        orig = D._coerce_eolr

        def strict(v):
            e = orig(v)
            if e not in D.MODEL_EOLR:
                raise ValueError('b14 紅向:_coerce_eolr 收緊到 %r(實得 %s)' % (D.MODEL_EOLR, e))
            return e
        sheet_ok = {}
        for tag, fn in (('原樣', orig), ('收緊在共用那一支', strict)):
            D._coerce_eolr = fn
            try:
                sh = D.get_model_ie_sheet(nm[0], 120, 'stf', nm[1])
                zs = sh.get('zones') or []
                sheet_ok[tag] = {'ok': sh.get('ok', True), '分區數': len(zs),
                                 '理論人數非空格數': sum(1 for z in zs for r in (z.get('rows') or []) if r.get('theory_operators') is not None)}
            except Exception as ex:                               # noqa: BLE001
                sheet_ok[tag] = {'例外': '%s: %s' % (type(ex).__name__, str(ex)[:160])}
        D._coerce_eolr = orig
        out['37-8-3 ③ STF 頁 get_model_ie_sheet'] = sheet_ok
        # 37-8-3 ①:重跑 _c958_scan.py(只讀,落檔改指沙盒)
        r = P13.run_tool(srv, '_c958_scan.py', [])
        out['37-8-3 ① _c958_scan'] = {'rc': r['rc'], 'tail': r['tail'][-1500:], '落檔': P13.jload(os.path.join(TOOLS_OUT, 'C958_寫入口母體_實得.json'))}
        # 37-1 ②:ob_header.eolr 那一欄 + 值域
        cols = [x['name'] for x in q(db, 'PRAGMA table_info(ob_header)')]
        out['37-1 ② ob_header.eolr'] = {'欄在': 'eolr' in cols,
                                        '值域': [x['eolr'] for x in q(db, 'SELECT DISTINCT eolr FROM ob_header ORDER BY eolr')] if 'eolr' in cols else None,
                                        '列數': one(db, 'SELECT COUNT(*) FROM ob_header')}
        # 38-3-1-b #2 ②:38-4 那一例 原封呼叫產品的 mp_pph / mp_converted
        pph = D.mp_pph(190, 95)
        out['38-4 例'] = {'mp_pph(190, 95)': pph, 'mp_converted(120, pph)': D.mp_converted(120, pph)}
        # 39-2 ② ③:zone_rollup 呼叫端 + 反面 groups=None(真合併群,5140 複本)
        g = q(db, """SELECT g.id, g.stage_id, g.segment, g.zone, g.seqs, g.eolr FROM model_ie_process_group g
                     JOIN model_ie_group_headcount h ON h.group_id=g.id AND h.eolr=g.eolr AND h.headcount IS NOT NULL
                     WHERE g.segment='cutting' ORDER BY g.id LIMIT 1""")[0]
        src = io.open(os.path.join(srv.root, 'flask_backend', 'database.py'), encoding='utf-8').read()
        calls = [ln.strip() for ln in src.splitlines() if 'zone_rollup(' in ln and not ln.strip().startswith(('def ', '#', '"', "'", '★'))]
        out['39-2 ② zone_rollup 呼叫行'] = calls
        out['39-2 樣本群'] = {k: g[k] for k in ('id', 'stage_id', 'segment', 'zone', 'eolr')}
        # 39-2 ② 反面:同一顆、同一頁 GET 兩次 —— 原樣 vs 行程內讓 zone_rollup 一律 groups=None(只在本行程、只在沙盒)
        mid = one(db, 'SELECT model_id FROM model_ie_stage WHERE id=?', g['stage_id'])
        zr = D.zone_rollup
        res39 = {}
        for tag in ('原樣', 'groups=None'):
            if tag == 'groups=None':
                D.zone_rollup = lambda rows, eolr, segment, zone, groups=None, _z=zr: _z(rows, eolr, segment, zone, groups=None)
            try:
                sh = D.get_model_ie_sheet(mid, g['eolr'] or 120, 'cutting', g['stage_id'])
                z = [x for x in (sh.get('zones') or []) if x.get('zone') == g['zone']]
                res39[tag] = {'zone_actual': z[0].get('zone_actual') if z else None, 'groups': len(z[0].get('groups') or []) if z else None}
            finally:
                D.zone_rollup = zr
        rows_ = q(db, 'SELECT seq, actual_operators FROM model_ie_process WHERE stage_id=? AND segment=? AND zone=?', g['stage_id'], g['segment'], g['zone'])
        res39['逐道 actual_operators 直加(C-103 之前的口徑)'] = sum(r['actual_operators'] for r in rows_ if r['actual_operators'] is not None)
        out['39-2 反面'] = res39
        # 39-6 ②:eolr 60 那一版的合併群個數
        out['39-6 ② 合併群 eolr 分布'] = {str(x['eolr']): x['n'] for x in q(db, 'SELECT eolr, COUNT(*) AS n FROM model_ie_process_group GROUP BY eolr')}
        # 36-12-6 / 36-12-7:群層合計量表今天在 5140 複本上 —— 逐顆 premise
        import importlib
        M = importlib.import_module('_c1014_qunceng_heji')
        tsk, gids = M.mudi()
        ok, bad, first_bad, wrq = 0, {}, None, {}
        passed = []
        for t in tsk:
            try:
                pre = M.premise(t)
                ok += 1
                wrq[pre['未入群道數']] = wrq.get(pre['未入群道數'], 0) + 1
                passed.append(t)
            except M.Bad as ex:
                k = re.sub(r'\d+', 'N', str(ex))[:60]
                bad[k] = bad.get(k, 0) + 1
                if first_bad is None:
                    first_bad = {'第幾顆': tsk.index(t) + 1, '訊息': str(ex)[:160]}
        out['36-12-6 逐顆 premise'] = {'顆數': len(tsk), 'premise 過': ok, 'Bad 分類': bad, '第一顆 Bad(main 會在這裡整趟停)': first_bad,
                                      '未入群道數分布(過的那些)': {str(k): v for k, v in sorted(wrq.items())}}
        # 36-12-7 ③:真的把 model_ie_row_actual 那一側動一格 ⇒ F2 那一條(ra1 == ra0)必須翻
        rev = None
        for t in (passed or tsk):
            ra0 = M.zone_row_actual(t)
            hit = [r for r in ra0 if r['actual_operators'] is not None]
            if not hit:
                continue
            x = hit[0]
            c = sqlite3.connect(db)
            c.execute('UPDATE model_ie_row_actual SET actual_operators=actual_operators+1 WHERE row_id=? AND eolr=?', (x['row_id'], x['eolr']))
            c.commit()
            ra1 = M.zone_row_actual(t)
            c.execute('UPDATE model_ie_row_actual SET actual_operators=actual_operators-1 WHERE row_id=? AND eolr=?', (x['row_id'], x['eolr']))
            c.commit()
            c.close()
            ra2 = M.zone_row_actual(t)
            rev = {'顆': M.tag_of(t), '格數': len(ra0), '動的那一格': {'eolr': x['eolr'], '前': x['actual_operators']},
                   'F2 條件(ra1 == ra0)動之後': ra1 == ra0, '還原後 == 開場': ra2 == ra0, '原欄 model_ie_process 那一欄同一趟': M.zone_actual_rows(t) == M.zone_actual_rows(t)}
            break
        out['36-12-7 ③ 真的動一格'] = rev
        # 36-13-1 二:拿一顆有合併群的真 stage 當樣本 ⇒ YB.men 必須當場 Bad,不得回落 C879-STD
        YB = importlib.import_module('c1016_yangben')
        gs = q(db, "SELECT g.model_id, g.stage_id, s.stage_name FROM model_ie_process_group g JOIN model_ie_stage s ON s.id=g.stage_id "
                   "WHERE (SELECT COUNT(*) FROM model_ie_stage s2 WHERE s2.model_id=g.model_id AND s2.stage_name=s.stage_name)=1 ORDER BY g.id LIMIT 1")
        yb = {}
        if gs:
            # 造情境(沙盒直寫):真資料的 model_key 不落檔 ⇒ 給那一顆換一個我自己取的 key,再拿它當樣本
            c = sqlite3.connect(db)
            c.execute('UPDATE model SET model_key=? WHERE id=?', ('B14-HASGROUP-%d' % gs[0]['model_id'], gs[0]['model_id']))
            c.commit()
            c.close()
            gs[0]['model_key'] = 'B14-HASGROUP-%d' % gs[0]['model_id']
            yb['有群那一顆'] = {'model_id': gs[0]['model_id'], 'stage_id': gs[0]['stage_id']}
            try:
                YB.men(gs[0]['model_key'], gs[0]['stage_name'])
                yb['有群那一顆 men()'] = '沒叫'
            except YB.YangbenBad as ex:
                yb['有群那一顆 men()'] = 'YangbenBad: %s' % re.sub(r'stage_name=\S+', 'stage_name=〔真名不記〕', str(ex))[:160]
        try:
            got = YB.men()
            yb['預設 NOMERGE'] = {'①合併群數': got['①合併群數'], '②缺列': len(got['②缺列']), '③多列': len(got['③多列']), '鍵數': got['鍵數'], '基準': got['基準']['model_key']}
        except YB.YangbenBad as ex:
            yb['預設 NOMERGE'] = 'YangbenBad: %s' % ex
        try:
            YB.men_hebing()
            yb['men_hebing C879-STD(群 41)'] = '過'
        except YB.YangbenBad as ex:
            yb['men_hebing C879-STD(群 41)'] = 'YangbenBad: %s' % ex
        out['36-13-1 二 / 三'] = yb
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b14_api.json', out)
    return 0


# ══ 段 2 · ui40(40-2a / 40-3 真畫面 + 36-14 條一紅向)═══════════════════════
JS_TH = r"""()=>{
  const out=[];
  document.querySelectorAll('tr[data-zone][data-seq] input.th-out, tr[data-zone][data-seq] input[data-full]').forEach(e=>{
    const tr=e.closest('tr');
    out.push({zone:tr.getAttribute('data-zone'), seq:tr.getAttribute('data-seq'), cls:String(e.className||'').split(/\s+/)[0],
              value:e.value, text:(e.textContent||''), full:e.getAttribute('data-full'), part:tr.getAttribute('data-rowpart')||''});
  });
  return out;
}"""


def seg_ui40():
    P13.seg_banner(2, 3, 'ui40')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    P13.mk_tools()
    srv = Srv(stt['root'], 5986, 'b14ui40', src=stt['seed_db'])
    try:
        db = srv.db
        env_in(srv)
        std, nm = stt['std'], stt['nm']
        sha0 = hashlib.sha256(open(db, 'rb').read()).hexdigest()[:16]
        import importlib
        M = importlib.import_module('_c901_screen')
        CC = importlib.import_module('cell_compare')
        body, _ = M.build_body()
        SRC, DER, PP = M.class_maps()
        PG = CC.post_group_key()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 's7ed')
            pages = {}
            for seg, pgi in body['pages'].items():
                pg.goto(srv.base + '/ie-edit?model_id=%d&segment=%s&eolr=%s&stage_id=%d' % (std[0], seg, pgi['eolr'], std[1]), wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('tr[data-zone][data-seq]', timeout=25000)
                except Exception:
                    pass
                pg.wait_for_timeout(1500)
                cells = pg.evaluate(JS_TH)
                th = [c for c in cells if c['cls'] == 'th-out']

                def dec(s):
                    s = (s or '').strip()
                    return len(s.split('.')[1]) if '.' in s else 0
                exp = {}
                for z in body['zones']:
                    if z['seg'] != seg:
                        continue
                    for r in z['rows']:
                        v = r['cells'].get('theory_operators')
                        if v is not None:
                            exp[(z['zone'], str(r['seq']))] = v
                pages[seg] = {'理論人數格數': len(th),
                              '理論人數逐格(分區 / 序 / 畫面 value / data-full / Excel)': [[c['zone'], c['seq'], c['value'], c['full'], exp.get((c['zone'], c['seq']))] for c in th][:40],
                              '顯示超過一位小數的格數': sum(1 for c in cells if dec(c['value']) > 1),
                              '顯示超過四位小數的格數': sum(1 for c in cells if dec(c['value']) > 4),
                              '衍生格總數': len(cells),
                              '顯示 == data-full 的格數(非空)': sum(1 for c in cells if c['full'] not in (None, '') and c['value'] == c['full']),
                              '整數值的衍生格 顯示帶小數點的格數': sum(1 for c in cells if c['full'] not in (None, '') and re.fullmatch(r'-?\d+(\.0+)?', c['full'] or '') and '.' in (c['value'] or ''))}
            out['40-2a / 40-3 逐頁'] = pages
            ctx.close()
            # 36-14 條一:NOMERGE 那一頁(裁斷機兩塊)—— 破壞第一塊那一格 ⇒ D 翻;同一格丟進舊尺(覆蓋)⇒ 不翻
            ctx, pg = P13.login_pg(br, srv, 's7ed')
            pg.goto(srv.base + '/ie-edit?model_id=%d&segment=cutting&eolr=120&stage_id=%d' % (nm[0], nm[1]), wait_until='domcontentloaded')
            try:
                pg.wait_for_selector('tr[data-zone][data-seq]', timeout=25000)
            except Exception:
                pass
            pg.wait_for_timeout(1500)
            api = pg.evaluate("async (u) => await (await fetch(u)).json()", '/api/model/%d/ie?segment=cutting&eolr=120&stage_id=%d' % (nm[0], nm[1]))
            coldec = {z['zone']: (z.get('col_dec') or {}) for z in (api.get('zones') or [])}
            raw = pg.evaluate(M.JS_SCAN)
            dom, _t = M.scan(pg)
            sub = {'zones': [z for z in body['zones'] if z['seg'] == 'cutting'], 'pages': body['pages']}
            a = M.compare(sub, dom, coldec, SRC, DER, PP, PG)
            twice = sum(1 for r in raw['rows'] if r.get('rowpart'))
            dom2 = json.loads(json.dumps({'%s\x00%s' % k: v for k, v in dom.items()}))
            dom2 = {tuple(k.split('\x00')): v for k, v in dom2.items()}
            tgt = dom2.get(('裁斷機', '1'))
            hit = None
            if tgt and 'cat' in tgt['cells']:
                tgt['cells']['cat']['value'] = 'B13破壞'
                hit = 'cat'
            b = M.compare(sub, dom2, coldec, SRC, DER, PP, PG)
            old = {}
            for r in raw['rows']:
                if r['newrow']:
                    continue
                old[(r['zone'], str(r['seq']))] = r
            c0 = M.compare(sub, old, coldec, SRC, DER, PP, PG)
            out['36-14 條一'] = {'帶 data-rowpart 的 tr': twice, '新尺(聯集)': {'D': a['D'], '量不到': a['量不到'], 'N': a['N']},
                               '新尺 破壞裁斷機 seq1 材料(第一塊)': {'D': b['D'], 'diff 指名': [x for x in b['diff'] if str(x['seq']) == '1' and x['zone'] == '裁斷機' and x.get('hit') == hit][:1]},
                               '舊尺(後掃到的蓋掉前面)': {'D': c0['D'], '量不到': c0['量不到'], 'N': c0['N']}}
            # 40-2a 對照組 / 40-3 ②:同一支比對器,把衍生格完整精度那一層換成顯示那一層(= 把四捨五入後的值存回去)⇒ 必須翻
            dom3 = json.loads(json.dumps({'%s\x00%s' % k: v for k, v in dom.items()}))
            dom3 = {tuple(k.split('\x00')): v for k, v in dom3.items()}
            for tr in dom3.values():
                for el in tr['cells'].values():
                    if el.get('full') is not None:
                        el['full'] = el['value']
            d3 = M.compare(sub, dom3, coldec, SRC, DER, PP, PG)
            out['40-3 ② 值那一層換成顯示那一層'] = {'公式欄 D 原樣': a['逐欄性']['公式']['D'], '公式欄 D 換層後': d3['逐欄性']['公式']['D']}
            ctx.close()
            br.close()
        out['沙盒庫 sha 進頁前 / 後'] = [sha0, hashlib.sha256(open(db, 'rb').read()).hexdigest()[:16]]
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b14_ui40.json', out)
    return 0


# ══ 段 3 · gate6(36-15:第 6 關包裝支原樣跑 + 檔名打錯 ⇒ 查不到)═══════════════
def seg_gate6():
    P13.seg_banner(3, 3, 'gate6')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    rec = P13.mk_tools()
    out['量表複本改處'] = {k: v for k, v in rec.items() if k in ('_c899_addrow.py', '_c898_pages.py', '_c1185_gate6.py')}
    src_sha = hashlib.sha256(open(os.path.join(P13.SRC_TOOLS, '_c899_addrow.py'), 'rb').read()).hexdigest()
    out['原檔 _c899_addrow.py sha256(DC 磁碟上,今天)'] = src_sha[:16]
    blob =subprocess.run(['git', '-C', r'D:\smartpn-datacenter', 'show', 'HEAD:DC/3_過程/工具/_c899_addrow.py'], capture_output=True).stdout
    out['原檔 _c899_addrow.py sha256(DC git HEAD 那一版)'] = hashlib.sha256(blob).hexdigest()[:16]
    srv = Srv(stt['root'], 5987, 'b14g6', src=stt['seed_db'])
    try:
        db = srv.db
        std = stt['std']
        mgr = Client(srv, 'manager')
        ed_id = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % std[0], {'user_id': ed_id})[0]
        for f in os.listdir(TOOLS_OUT):
            if f.startswith('C899_新增與刪除_實得_'):
                os.remove(os.path.join(TOOLS_OUT, f))
        go = os.path.join(TOOLS, '_c1185_gate6_out.json')
        if os.path.exists(go):
            os.remove(go)
        tb = hashlib.sha256(open(os.path.join(TOOLS, '_c899_addrow.py'), 'rb').read()).hexdigest()
        r = P13.run_tool(srv, '_c1185_gate6.py', [], {'B13_MID': str(std[0]), 'B13_SID': str(std[1])}, timeout=1800)
        out['_c1185_gate6'] = {'rc': r['rc'], 'sec': r['sec'], 'tail': r['tail'][-2500:]}
        out['被測支複本 sha 跑前 / 跑後'] = [tb[:16], hashlib.sha256(open(os.path.join(TOOLS, '_c899_addrow.py'), 'rb').read()).hexdigest()[:16]]
        g = P13.jload(go)
        out['_c1185_gate6_out'] = {k: g.get(k) for k in ('被測支sha前後', '合計', '帳號', 'glob')} if g else None
        if g:
            out['判準逐條'] = [{'條': x['條'], '合': x['合'], '量不到': x.get('量不到', False)} for x in g['判準逐條']]
        lf = [f for f in os.listdir(TOOLS_OUT) if f.startswith('C899_新增與刪除_實得_')]
        out['落檔名'] = lf
        # 36-15 ④ ③:檔名打錯 ⇒ 第 6 關要變【查不到】,不是過
        sys.path.insert(0, P13.SRC_TOOLS)
        import importlib
        G = importlib.import_module('_c906_gate6')
        tmp = tempfile.mkdtemp(prefix='b14_g6luo_', dir=BOX)
        rev = {}
        if lf:
            for tag, name in (('名字對', lf[0]), ('名字打錯', lf[0].replace('C899_新增與刪除_實得_', 'C899_新增與刪掉_實得_'))):
                d = os.path.join(tmp, tag)
                os.makedirs(d)
                shutil.copy(os.path.join(TOOLS_OUT, lf[0]), os.path.join(d, name))
                try:
                    cr = G.collect(luo=d, prod_ts=0)        # prod_ts=0:不套新鮮度(只看找不找得到、判不判得出)
                    row6 = [x for x in cr['六關'] if x['#'] == 6][0]
                    rev[tag] = {'檔名': name, '第 6 關狀態': row6['狀態'], '實得': str(row6.get('實得'))[:200]}
                except Exception as ex:                       # noqa: BLE001
                    rev[tag] = {'檔名': name, '例外': '%s: %s' % (type(ex).__name__, str(ex)[:200])}
        out['36-15 ④ ③ 檔名打錯'] = rev
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b14_gate6.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'api': seg_api, 'ui40': seg_ui40, 'gate6': seg_gate6}[sys.argv[1]]())
