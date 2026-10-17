# -*- coding: utf-8 -*-
"""編制表 72 格 · 第三批(對齊 2026-10-15 定案)第 10、11、12 條。第 13 條(打粗水洗)查不到規格依據停手;第 14 條撞 S2 停手。
依據(v3 條號):e1 §全檔(定案_20261015_編制表IE_EOLR欄位_取MP依據)、e2 §四(IE MP 取 IE 算好的)、b §②區塊B_鞋型明細 O 欄(上月實際)。
演練複本上跑(不動 5140);manager 在畫面上操作。複本裡把 Model 58 的 60 版實際人數改成 120 版的 2 倍(只動複本),60/120 兩版才分得開。
  T1 欄位在每列最前面;下拉只有 120 / 60(與空白);API 送 90 → 拒收、庫不變                         (e1 驗收 1)
  T2 進度表 135 → 預設 120   T3 進度表 120 → 預設 120(邊界)   T4 119 → 60   T5 100 → 60               (e1 驗收 2~5)
  T6 把某列 120 切 60 → 該列 MP 逐格 = IE 該 Model 60 版;切回 120 逐格 = 120 版                        (e1 驗收 6;第 10 條)
  T7 切換只影響該列,同一線別另一列不動                                                              (e1 驗收 7)
  T8 /eolr-settings 改成「已移除」說明、三頁入口拿掉、POST 回失敗不寫庫;舊表設 1A=60 也不影響明細       (e1 驗收 8;第 12 條)
  T9 預設版 IE 沒資料的列 → 紅底、IE EOLR 欄空、編制仍可填(不擋單)、MP 不自動取另一版                  (e1 驗收 9)
  T10 編制沒填顯示空白(不是 45);上月實際線別一格,填 2353 → 存得住;沒有被勾走的列 C2B = 合計           (第 11 條)
  L1 viewer 下拉與上月實際 disabled   L2 viewer/editor 打 row_eolr → 403、庫不變   L3 回頭查庫
紅向(全部過 tools/redframe.py 框架):R1 預設反過來 → T2;R2 邊界寫成 >120 → T3;R3 切換連動同線別 → T7;
  R4 自動改取有資料的版 → T9;R5 編制預設回到合計 → T10;R6 MP 改回不分 EOLR 的 Model MP → T6;R7 線別×月份 EOLR 恢復可寫 → T8
用法:python test_bianzhi_b3.py
"""
import json, os, re, sqlite3, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402

SHOTS = os.environ.get('B3_SHOTS') or os.path.join(tempfile.gettempdir(), 'bz_b3_shots')
_P = "import sys as _s\n_A = _s.modules['app']\n_d = _A.db\n"
RED = {
    '紅向R1_預設反過來': (_P + "_o = _d.ie_eolr_default\ndef _f(v):\n    e, w = _o(v)\n    return ({120: 60, 60: 120}.get(e, e), w)\n_d.ie_eolr_default = _f\nassert _d.ie_eolr_default is not _o\n", 'T2'),
    '紅向R2_邊界寫成大於120': (_P + "_o = _d.ie_eolr_default\ndef _f(v):\n    vals = [float(x) for x in (v or []) if x not in (None, '') and float(x) > 0]\n"
                             "    if vals and all(x == 120 for x in vals):\n        return 60, ''\n    return _o(v)\n_d.ie_eolr_default = _f\nassert _d.ie_eolr_default is not _o\n", 'T3'),
    '紅向R3_切換連動同線別': (_P + "_o = _d.set_bianzhi_row_eolr\ndef _f(month, lean, group_key, eolr, user=''):\n    r = _o(month, lean, group_key, eolr, user)\n"
                            "    if r.get('ok') and r.get('eolr'):\n        c = _d.get_conn()\n        try:\n            seq, groups, _n = _d.model_merge_groups(c)\n"
                            "            for k in seq:\n                g = groups[k]\n                if g['lean'] == lean and g['group_key'] != group_key:\n"
                            "                    c.execute('INSERT OR REPLACE INTO bianzhi_row_eolr(month,lean,group_key,eolr) VALUES(?,?,?,?)', (month, lean, g['group_key'], r['eolr']))\n"
                            "            c.commit()\n        finally:\n            c.close()\n    return r\n_d.set_bianzhi_row_eolr = _f\nassert _d.set_bianzhi_row_eolr is not _o\n", 'T7'),
    '紅向R4_自動改取有資料的版': (_P + "_o = _d.row_ie_mp\ndef _f(g, row_eolr, cache):\n    r = _o(g, row_eolr, cache)\n    if r['ie_eolr_missing'] and r['ie_eolr_chosen']:\n"
                                "        other = 60 if r['ie_eolr_chosen'] == 120 else 120\n        r2 = _o(dict(g, prog_eolr=[other]), {}, cache)\n        if not r2['ie_eolr_missing']:\n            return r2\n    return r\n"
                                "_d.row_ie_mp = _f\nassert _d.row_ie_mp is not _o\n", 'T9'),
    '紅向R5_編制預設回到合計': (_P + "_o = _d.get_bianzhi_detail\ndef _f(month):\n    r = _o(month)\n    for lg in r.get('leans', []):\n        for m in lg['models']:\n"
                              "            if m.get('bianzhi') is None and m.get('total_k') is not None:\n                m['bianzhi'] = m['total_k']\n    return r\n_d.get_bianzhi_detail = _f\nassert _d.get_bianzhi_detail is not _o\n", 'T10'),
    '紅向R6_MP改回不分EOLR': (_P + "_o = _d.row_ie_mp\ndef _f(g, row_eolr, cache):\n    r = _o(g, row_eolr, cache)\n    if g.get('model_id'):\n"
                             "        c = _d.get_conn()\n        m = c.execute('SELECT cutting_mp, stitching_mp, assembly_mp FROM model WHERE id=?', (g['model_id'],)).fetchone()\n        c.close()\n"
                             "        r['mp'] = {'cutting': m[0], 'stitching': m[1], 'assembly': m[2]}\n    return r\n_d.row_ie_mp = _f\nassert _d.row_ie_mp is not _o\n", 'T6'),
    '紅向R7_線別EOLR恢復可寫': (_P + "from flask import request as _rq, jsonify as _js\n_o = _A.app.view_functions['set_eolr_setting']\n"
                              "def _f():\n    d = _rq.get_json(silent=True) or {}\n    return _js(_d.set_eolr_setting(d.get('lean'), d.get('month', '2026-06'), d.get('eolr', 120), ''))\n"
                              "_A.app.view_functions['set_eolr_setting'] = _f\nassert _A.app.view_functions['set_eolr_setting'] is not _o\n", 'T8'),
}


def derived(rh, model_id, eolr):
    code = ("import sys, os, json\nsys.path.insert(0, %r)\nos.environ['ATLAS_DB'] = %r\nimport database as db\n"
            "d = db.get_model_mp_derived(%d, %d) or {}\nprint(json.dumps({k: d.get(k) for k in ('cutting','stitching','assembly')}))\n"
            % (os.path.join(ROOT, 'flask_backend'), rh.db, model_id, eolr))
    r = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace')
    return json.loads(r.stdout.strip().splitlines()[-1])


def run(mode, extra=''):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:500]))

    shots = os.path.join(SHOTS, mode); os.makedirs(shots, exist_ok=True)
    with Rehearsal(extra_code=extra) as rh, sync_playwright() as p:
        def rw(sql, *a):
            c = sqlite3.connect(rh.db)
            try:
                r = c.execute(sql, a).fetchall(); c.commit(); return r
            finally:
                c.close()
        # ── 造母體(只在複本)──
        vers = {}
        for mid, in rw("SELECT DISTINCT model_id FROM model_ie_process"):
            vers[mid] = {e for (e,) in rw("SELECT DISTINCT a.eolr FROM model_ie_row_actual a JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=? AND a.actual_operators IS NOT NULL", mid)}
        both = [m for m, v in vers.items() if {60, 120} <= v and m != rh.model]
        only120 = [m for m, v in vers.items() if v == {120}]
        art_of = lambda m: (rw("SELECT art FROM ob_articles WHERE model_id=? ORDER BY art LIMIT 1", m) or [[None]])[0][0]

        key_of = lambda m: rw("SELECT model_key FROM model WHERE id=?", m)[0][0]
        mB = next(m for m in both if art_of(m)); mC = next(m for m in both if art_of(m) and m != mB)
        mD = next(m for m in both if art_of(m) and m not in (mB, mC)); mE = next(m for m in only120 if art_of(m))
        # 群鍵是 M:<model_key>;複本裡 model_key 有重複/空白 → 這幾顆改成唯一 key(只動複本),兩列才不會撞成同一把鍵
        for m in (rh.model, mB, mC, mD, mE):
            rw("UPDATE model SET model_key=? WHERE id=?", 'B3K-%d' % m, m)
        rw("UPDATE model_ie_row_actual SET actual_operators = actual_operators * 2 WHERE eolr=60 AND row_id IN (SELECT id FROM model_ie_process WHERE model_id=?)", rh.model)
        rw("UPDATE ds04_version SET is_current=0")
        vid = rw("INSERT INTO ds04_version(name,working_days,daily_hours,created_at,created_by,is_current) VALUES('B3驗收版',22,8,datetime('now'),'b3',1) RETURNING id")[0][0]
        plan = [('1A', rh.model, 135), ('1A', mB, 120), ('2A', mC, 119), ('3A', mD, 100), ('4A', mE, 100)]
        for i, (ln, m, php) in enumerate(plan):
            rw("INSERT INTO ds04_orders(dept,lean,model_name,art,order_no,qty,is_deleted,version_id,per_hour_output,created_at) VALUES('CSA',?,?,?,?,1000,0,?,?,datetime('now'))",
               ln, 'B3-%d' % i, art_of(m), 'B3-ORD-%d' % i, vid, php)
        gk = {m: 'M:%s|out:0' % key_of(m) for _, m, _ in plan}
        lean_of = {m: ln for ln, m, _ in plan}
        exp = {e: derived(rh, rh.model, e) for e in (60, 120)}
        expE120 = derived(rh, mE, 120)
        br = p.chromium.launch()

        def login(user):
            pg = br.new_page(viewport={'width': 1700, 'height': 1000}); pg.on('dialog', lambda d: d.accept())
            pg.goto(rh.base + '/login'); pg.fill('#username', user); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
            return pg

        def open_bz(pg):
            pg.goto(rh.base + '/bianche'); pg.wait_for_selector('#csaDetailContainer .ie-eolr-sel', timeout=40000); pg.wait_for_timeout(1200)

        def settle(pg):
            try:
                pg.wait_for_load_state('networkidle', timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(1200)

        def row(pg, m):
            return pg.evaluate("""(g)=>{const td=document.querySelector('#csaDetailContainer td.ie-eolr-cell[data-gk="'+g+'"]'); if(!td) return null;
                const tr=td.parentElement; const s=td.querySelector('select');
                return {first: tr.cells[0]===td, sel: s.value, opts:[...s.options].map(o=>o.value), dis: s.disabled, bg: getComputedStyle(td).backgroundColor,
                        red: tr.classList.contains('ie-eolr-missing'), bz: tr.cells[8].querySelector('input').value, bzph: tr.cells[8].querySelector('input').placeholder,
                        bzdis: tr.cells[8].querySelector('input').disabled, cells:[...tr.cells].map(c=>c.innerText.trim())};}""", gk[m])

        def api_rows(pg):
            d = pg.evaluate("async()=>await (await fetch('/api/bianzhi/detail?month='+month())).json()")
            out = {}
            for lg in d.get('leans', []):
                for r in lg['models']:
                    out[(lg['lean'], r['group_key'])] = r
                out['#LEAN:' + lg['lean']] = {'last_actual': lg.get('last_actual')}
            return out

        def pick(pg, m, val):
            pg.locator('#csaDetailContainer td.ie-eolr-cell[data-gk="%s"] select' % gk[m]).select_option(val); settle(pg)

        mp3 = lambda r: {k: r.get(k) for k in ('cutting', 'stitching', 'assembly')}
        pm = login('manager'); open_bz(pm)
        a0 = api_rows(pm)
        rA = row(pm, rh.model)
        bad = pm.evaluate("async(b)=>{const r=await fetch('/api/bianzhi/row_eolr',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});return {s:r.status,j:await r.json()}}",
                          {'month': pm.evaluate('month()'), 'lean': '1A', 'group_key': gk[rh.model], 'eolr': 90})
        n90 = rw("SELECT COUNT(*) FROM bianzhi_row_eolr")[0][0]
        ck('T1', 'IE EOLR 在每列最前面、下拉 %s;API 送 90 → %s、庫 %d 筆' % (rA and rA['opts'], bad['j'], n90),
           rA and rA['first'] and rA['opts'] == ['', '120', '60'] and bad['j'].get('ok') is False and n90 == 0, (rA, bad, n90))
        for fid, m, want in (('T2', rh.model, '120'), ('T3', mB, '120'), ('T4', mC, '60'), ('T5', mD, '60')):
            r = row(pm, m); api = a0.get((lean_of[m], gk[m]), {})
            ck(fid, '進度表 %s → 預設 %s(畫面 %s、API 預設 %s)' % ([x for x in plan if x[1] == m][0][2], want, r and r['sel'], api.get('ie_eolr_default')),
               r and r['sel'] == want and str(api.get('ie_eolr_default')) == want, (r and r['sel'], api.get('ie_eolr_default'), api.get('ie_eolr_why')))
        pm.screenshot(path=os.path.join(shots, 'T1_T5.png'), full_page=True)
        # T6 / T7
        b_before = (row(pm, mB)['sel'], mp3(api_rows(pm)[(lean_of[mB], gk[mB])]))
        pick(pm, rh.model, '60'); a60 = api_rows(pm); s60 = row(pm, rh.model)['sel']
        b_after = (row(pm, mB)['sel'], mp3(a60[(lean_of[mB], gk[mB])]))
        pick(pm, rh.model, '120'); a120 = api_rows(pm); s120 = row(pm, rh.model)['sel']
        ck('T6', '切 60 → MP %s(IE 60 版 %s);切回 120 → %s(IE 120 版 %s)' % (mp3(a60[(lean_of[rh.model], gk[rh.model])]), exp[60], mp3(a120[(lean_of[rh.model], gk[rh.model])]), exp[120]),
           s60 == '60' and s120 == '120' and mp3(a60[(lean_of[rh.model], gk[rh.model])]) == exp[60] and mp3(a120[(lean_of[rh.model], gk[rh.model])]) == exp[120] and exp[60] != exp[120],
           (s60, s120, mp3(a60[(lean_of[rh.model], gk[rh.model])]), mp3(a120[(lean_of[rh.model], gk[rh.model])]), exp))
        ck('T7', '同線別 1A 另一列在切換前後不變:%s → %s' % (b_before, b_after), b_before == b_after and b_before[0] == '120', (b_before, b_after))
        # T8
        rw("INSERT OR REPLACE INTO lean_eolr_settings(lean, month, eolr, updated_by, updated_at) VALUES('1A', ?, 60, 'b3', datetime('now'))", pm.evaluate('month()'))
        les0 = rw("SELECT lean, month, eolr FROM lean_eolr_settings ORDER BY lean, month")
        post = pm.evaluate("async()=>{const r=await fetch('/api/eolr-settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({lean:'2A',month:month(),eolr:60})});return {s:r.status}}")
        les1 = rw("SELECT lean, month, eolr FROM lean_eolr_settings ORDER BY lean, month")
        pm.goto(rh.base + '/eolr-settings'); removed = pm.locator('#eolr-removed').count(); has_sel = pm.locator('select').count()
        links = {}
        for path, ready in (('/bianche', '#csaDetailContainer .ie-eolr-sel'), ('/ds04', '#selVersion'), ('/allocation', 'body')):
            pm.goto(rh.base + path); pm.wait_for_selector(ready, timeout=40000)
            links[path] = pm.locator('a[href="/eolr-settings"]').count()
        open_bz(pm); still = row(pm, rh.model)['sel']
        ck('T8', '/eolr-settings 已移除(說明 %d、下拉 %d);三頁入口 %s;POST → %s、舊表 %s → %s;舊表 1A=60 下明細仍 %s' % (removed, has_sel, links, post['s'], len(les0), len(les1), still),
           removed == 1 and has_sel == 0 and set(links.values()) == {0} and post['s'] == 410 and les0 == les1 and still == '120', (removed, has_sel, links, post, les0, les1, still))
        # T9
        rE = row(pm, mE); apiE = api_rows(pm)[(lean_of[mE], gk[mE])]
        fill = pm.locator('#csaDetailContainer td.ie-eolr-cell[data-gk="%s"]' % gk[mE]).locator('xpath=..').locator('td').nth(8).locator('input')
        fill.click(); fill.fill('7'); pm.locator('body').click(position={'x': 5, 'y': 5}); settle(pm)
        bzE = rw("SELECT headcount FROM bianzhi_group_manual WHERE lean='4A' AND group_key=?", gk[mE])
        ck('T9', '預設 60 但 IE 只有 120 版 → 紅底 %s、IE EOLR 欄「%s」、MP %s(不得等於 120 版 %s)、編制仍填得進 %s' % (rE and rE['red'], rE and rE['sel'], mp3(apiE), expE120, bzE),
           rE and rE['red'] and rE['sel'] == '' and apiE.get('ie_eolr') is None and apiE.get('ie_eolr_missing') and mp3(apiE) == {'cutting': None, 'stitching': None, 'assembly': None}
           and mp3(apiE) != expE120 and [r[0] for r in bzE] == [7.0], (rE, mp3(apiE), apiE.get('ie_eolr_missing'), bzE))
        # T10
        open_bz(pm); rC = row(pm, mC); apiC = api_rows(pm)[(lean_of[mC], gk[mC])]
        la = pm.locator('#lean-2A input.last-actual-inp')
        la.click(); la.fill('2353'); pm.locator('body').click(position={'x': 5, 'y': 5}); settle(pm)
        open_bz(pm); la_v = pm.locator('#lean-2A input.last-actual-inp').input_value()
        la_db = rw("SELECT last_actual FROM bianzhi_group_manual WHERE lean='2A' AND group_key='#LEAN'")
        pm.screenshot(path=os.path.join(shots, 'T10.png'), full_page=True)
        ck('T10', '編制沒填「%s」(placeholder %s、API %s;合計 %s);上月實際 2353 → 畫面 %s、庫 %s;C2B %s = 合計' % (rC and rC['bz'], rC and rC['bzph'], apiC.get('bianzhi'), apiC.get('total_k'), la_v, la_db, apiC.get('c2b')),
           rC and rC['bz'] == '' and rC['bzph'] == '未填' and apiC.get('bianzhi') is None and apiC.get('total_k') is not None
           and la_v in ('2353', '2353.0') and [r[0] for r in la_db] == [2353.0] and apiC.get('c2b') == round(apiC['total_k'], 1),
           (rC and rC['bz'], apiC.get('bianzhi'), apiC.get('total_k'), la_v, la_db, apiC.get('c2b')))
        # 三層
        pv = login('viewer'); open_bz(pv)
        rv = row(pv, rh.model); lav = pv.locator('#lean-2A input.last-actual-inp').is_disabled()
        ck('L1', '入口:viewer 的 IE EOLR 下拉 disabled=%s、上月實際 disabled=%s' % (rv and rv['dis'], lav), rv and rv['dis'] and lav, (rv, lav))
        pe = login('editor')
        api = lambda pg: pg.evaluate("async(g)=>{const r=await fetch('/api/bianzhi/row_eolr',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({month:'2026-06',lean:'2A',group_key:g,eolr:120})});return r.status}", gk[mC])
        before = rw("SELECT * FROM bianzhi_row_eolr ORDER BY lean, group_key")
        sv, se = api(pv), api(pe)
        after = rw("SELECT * FROM bianzhi_row_eolr ORDER BY lean, group_key")
        ck('L2', 'API:viewer %s、editor %s(要 403);庫不變' % (sv, se), sv == 403 and se == 403 and before == after, (sv, se, before == after))
        rows_db = rw("SELECT lean, group_key, eolr FROM bianzhi_row_eolr ORDER BY lean")
        ck('L3', '回頭查庫:bianzhi_row_eolr 只有切過的那一列 %s(=120);M064 兩處都在' % rows_db,
           rows_db == [('1A', gk[rh.model], 120)] and 'last_actual' in [c[1] for c in rw("PRAGMA table_info(bianzhi_group_manual)")], rows_db)
        br.close()
    return res


def main():
    modes = [('正向', '', None)] + [(k, v[0], v[1]) for k, v in RED.items()]
    if len(sys.argv) > 1 and sys.argv[1] == '--only-pos':
        modes = modes[:1]
    verdict, VERDICTS, base = {}, [], {}
    for name, extra, red in modes:
        print('=' * 60); print('【%s】' % name)
        try:
            res = run(name, extra)
        except Exception as ex:
            print('  ✗ 中斷:%s: %s' % (ex.__class__.__name__, str(ex)[:400])); res = [('中斷', False, str(ex))]
        fails = [r[0] for r in res if not r[1]]
        if red is None:
            verdict[name] = not fails; base = RF.observations(res)
        else:
            v = RF.judge(name, red, base, res); VERDICTS.append(v); print('  ' + v.line())
            verdict[name] = v.counted
        print('  → 沒過:', fails or '無')
    print('=' * 60)
    for k, v in verdict.items():
        print(('[OK] ' if v else '[X]  ') + k)
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if all(verdict.values()) else 1)


if __name__ == '__main__':
    main()
