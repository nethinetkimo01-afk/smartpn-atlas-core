# -*- coding: utf-8 -*-
"""編制表 72 格 · 第二批第 5~9 條(第 0 條另見 test_bianzhi_b2_0.py)。演練複本上跑(不動 5140),manager 在畫面上操作。
  K5 平均上班時數存不進卻顯示已儲存(⑨系統基本功能 第 5 條):畫面填 200 → 提示「儲存失敗:…DS-04…」、不得出現「已儲存」;
     庫裡沒多出 working_hours 那一格;格子還原成 DS-04 現用版 22×8 = 176
     ※「要能在畫面填」那半條撞 S2(M2 10_SPEC P-5-2 月參唯一入口 /ds04 vs J09),停手待 Jim,本檔不測可填
  K6 上月人數存的是本月值:OCS 自動化/倉庫 的「上月」填 7 → 庫裡上個月那一列 = 7、本月沒有那一列;重開頁上月 7、本月空白;自動化上月小計 +7
  K7 本月進度表總量要能在畫面填(a1 §區塊C N2「手工(從進度表帶入)」):有輸入格;填 728043 → 庫裡 total_qty = 728043;重開頁仍是 728043
  K8 品包、副總室直間比顯示「-」(v3 b §① G15/H15、G21/H21):API 回「-」、畫面兩格都是「-」(不是沒資料的「—」)
  K9 DS-04 版本狀態三態下拉(v3 b §⑮ C167):三個選項;選「已確認」→ 提示已存、庫裡 status = 已確認、留痕一筆;重開頁仍是已確認
  L1~L3 三層:viewer 在 DS-04 看不到下拉、editor/viewer 打狀態 API → 403、亂填狀態 → ok:false,三次都沒動庫
紅向(各自翻紅):
  R5 後端改回「不存也回 ok」→ K5 翻紅      R6 前端「上月」改回存本月 → K6 翻紅      R7 前端拿掉總量輸入格 → K7 翻紅
  R8 前端把「-」畫成「—」→ K8 翻紅           R9 後端狀態不寫庫也回 ok → K9 翻紅
用法:python test_bianzhi_b2.py [--only-pos]
"""
import json, os, re, sqlite3, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402  紅向框架(第十六項第 1 件)

SHOTS = os.environ.get('B2_SHOTS') or os.path.join(tempfile.gettempdir(), 'bz_b2_shots')
# 模式名 → (伺服器 monkeypatch, 頁面字串替換 {頁面路徑: [(原, 改)]}, 該翻紅的斷言)
MODES = {
    '正向': ('', {}, None),
    '紅向R5_存不進也回ok': ("import sys as _s\n_A = _s.modules['app']\n_o = _A.db.set_bianzhi_monthly_manual\n"
                         "def _f(month, key, value):\n"
                         "    if key == 'working_hours':\n        return {'ok': True}\n"
                         "    return _o(month, key, value)\n"
                         "_A.db.set_bianzhi_monthly_manual = _f\n", {}, 'K5'),
    '紅向R6_上月存本月': ('', {'bianche': [("(which === 'last') ? prevMonth(month()) : month()", "month()")]}, 'K6'),
    '紅向R7_總量不給填': ('', {'bianche': [("new Set(['total_qty','avg_lc'", "new Set(['avg_lc'")]}, 'K7'),
    # R8 還原成第二批前的舊寫法(「-」與 null 一起畫成「—」);只拿掉那一行不會紅(下一行 typeof string 仍回「-」)
    '紅向R8_減號畫成破折號': ('', {'bianche': [("if (v === '-') return '<span class=\"ratio-na\">-</span>';", "if (v === '-') return '<span style=\"color:#C7C7CC\">—</span>';")]}, 'K8'),
    '紅向R9_狀態不寫庫': ("import sys as _s\n_A = _s.modules['app']\n"
                       "_A.db.set_ds04_version_status = lambda vid, st, user='': {'ok': True, 'version_id': vid, 'status': st}\n", {}, 'K9'),
}


def run(mode, extra, subs):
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
        rw("UPDATE ds04_version SET is_current=0")
        vid = rw("INSERT INTO ds04_version(name,working_days,daily_hours,created_at,created_by,is_current) VALUES('B2驗收版',22,8,datetime('now'),'b2',1) RETURNING id")[0][0]
        br = p.chromium.launch()

        def login(user):
            pg = br.new_page(viewport={'width': 1600, 'height': 1000})
            pg.on('dialog', lambda d: d.accept())
            def mk(pairs):
                def fix(route):   # 只能收一個參數:兩個參數時 playwright 會把 request 塞進第二個
                    try:
                        r = route.fetch(); t = r.text()
                        for a, b in pairs:
                            t = RF.replace_once(t, a, b)   # 機制層:錨點恰好一處、換了要變
                        route.fulfill(response=r, body=t)
                    except Exception as ex:
                        print('  ✗ 紅向攔截失敗:%s: %s' % (ex.__class__.__name__, str(ex)[:300])); sys.stdout.flush()
                        route.abort()
                return fix
            for page_name, pairs in subs.items():
                pg.route(re.compile(r'/%s(\?.*)?$' % page_name), mk(pairs))
            pg.goto(rh.base + '/login'); pg.fill('#username', user); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
            return pg

        def open_bz(pg):
            pg.goto(rh.base + '/bianche'); pg.wait_for_selector('#monthlyPanel table', timeout=30000); pg.wait_for_timeout(1500)

        def settle(pg):
            try:
                pg.wait_for_load_state('networkidle', timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(1000)

        def fill_toast(pg, loc, val):
            """填值、失焦,抓失焦後跳出的提示字(提示會自己消失,要在它出現時讀)。"""
            pg.evaluate("document.getElementById('toast').style.display='none'")
            loc.click(); loc.fill(str(val)); pg.locator('body').click(position={'x': 5, 'y': 5})
            try:
                pg.wait_for_function("document.getElementById('toast').style.display==='block'", timeout=8000)
                t = pg.evaluate("document.getElementById('toast').textContent")
            except Exception:
                t = None
            settle(pg); return t

        def monthly_input(pg, label):
            return pg.locator('#monthlyPanel tr', has=pg.locator('td', has_text=re.compile('^%s$' % re.escape(label)))).locator('input').first

        def monthly_cell(pg, label):
            return pg.evaluate("""(l)=>{const r=[...document.querySelectorAll('#monthlyPanel tr')].find(r=>r.cells[0]&&r.cells[0].innerText.trim()===l);
                if(!r) return null; const i=r.cells[1].querySelector('input'); return i?{input:true,v:i.value}:{input:false,v:r.cells[1].innerText.trim()}}""", label)

        def dept_input(pg, unit, section, group, which):
            return pg.locator('#deptDetail-%s input[onblur*="\'%s\',\'%s\',\'%s\'"]' % (unit, section, group, which)).first

        pm = login('manager'); open_bz(pm)
        cur_m = pm.evaluate("month()")
        y, mo = int(cur_m[:4]), int(cur_m[5:7]) - 1
        prev_m = '%04d-%02d' % ((y - 1, 12) if mo == 0 else (y, mo))

        # ── K5 平均上班時數 ──
        n_wh0 = rw("SELECT COUNT(*) FROM bianzhi_monthly_manual WHERE month=? AND key='working_hours'", cur_m)[0][0]
        toast = fill_toast(pm, monthly_input(pm, '本月平均上班時數'), '200')
        n_wh1 = rw("SELECT COUNT(*) FROM bianzhi_monthly_manual WHERE month=? AND key='working_hours'", cur_m)[0][0]
        wh_after = monthly_cell(pm, '本月平均上班時數')
        pm.screenshot(path=os.path.join(shots, 'K5.png'), full_page=True)
        ck('K5', '平均上班時數填 200 → 提示「%s」(要是失敗並講到 DS-04、不得是已儲存);庫裡 working_hours %d → %d 筆;格子還原為 %s(DS-04 22×8 = 176)' % (toast, n_wh0, n_wh1, wh_after),
           toast is not None and toast.startswith('儲存失敗') and 'DS-04' in toast and '已儲存' not in toast and n_wh0 == n_wh1
           and wh_after and wh_after['v'] in ('176', '176.0'), (toast, n_wh0, n_wh1, wh_after))

        # ── K6 上月人數 ──
        def ocs():
            open_bz(pm); pm.click('button.unit-tab[data-tab="OCS"]'); pm.wait_for_timeout(600)

        def sub_last():
            return pm.evaluate("(()=>{const r=document.querySelector('#deptDetail-OCS tr.unit-subtotal[data-unit=\"自動化\"]');return r?r.querySelector('[data-col=last]').innerText.trim():null})()")
        rw("DELETE FROM bianche_dept_hc WHERE dept='OCS' AND group_name='自動化／倉庫' AND month IN (?,?)", cur_m, prev_m)
        ocs(); s0 = sub_last()
        fill_toast(pm, dept_input(pm, 'OCS', '自動化', '倉庫', 'last'), '7')
        db_prev = rw("SELECT headcount FROM bianche_dept_hc WHERE dept='OCS' AND month=? AND group_name='自動化／倉庫'", prev_m)
        db_cur = rw("SELECT headcount FROM bianche_dept_hc WHERE dept='OCS' AND month=? AND group_name='自動化／倉庫'", cur_m)
        ocs()
        v_last = dept_input(pm, 'OCS', '自動化', '倉庫', 'last').input_value()
        v_this = dept_input(pm, 'OCS', '自動化', '倉庫', 'this').input_value()
        s1 = sub_last()
        pm.screenshot(path=os.path.join(shots, 'K6.png'), full_page=True)
        ck('K6', '上月填 7 → 庫裡 %s = %s、%s = %s;重開頁 上月「%s」本月「%s」;自動化上月小計 %s → %s' % (prev_m, db_prev, cur_m, db_cur, v_last, v_this, s0, s1),
           [r[0] for r in db_prev] == [7.0] and db_cur == [] and v_last in ('7', '7.0') and v_this == ''
           and s0 is not None and s1 is not None and abs(float(s1) - float(s0) - 7) < 1e-9, (db_prev, db_cur, v_last, v_this, s0, s1))

        # ── K7 本月進度表總量 ──
        open_bz(pm)
        tq0 = monthly_cell(pm, '本月進度表總量')
        if tq0 and tq0['input']:
            fill_toast(pm, monthly_input(pm, '本月進度表總量'), '728043')
        db_tq = rw("SELECT value FROM bianzhi_monthly_manual WHERE month=? AND key='total_qty'", cur_m)
        open_bz(pm); tq1 = monthly_cell(pm, '本月進度表總量')
        pm.screenshot(path=os.path.join(shots, 'K7.png'), full_page=True)
        ck('K7', '本月進度表總量是輸入格(%s);填 728043 → 庫裡 %s;重開頁 %s' % (tq0, db_tq, tq1),
           tq0 and tq0['input'] and [r[0] for r in db_tq] == [728043.0] and tq1 == {'input': True, 'v': '728043'}, (tq0, db_tq, tq1))

        # ── K8 品包、副總室直間比 ──
        api_sum = pm.evaluate("async(m)=>await (await fetch('/api/bianzhi/summary?month='+m)).json()", cur_m)
        found = {}

        def walk(o):
            if isinstance(o, dict):
                if o.get('unit') in ('品包', '副總室'):
                    found[o['unit']] = (o.get('ratio_last'), o.get('ratio_this'))
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(api_sum)
        ui = pm.evaluate("""()=>{const o={};for(const u of ['品包','副總室']){const r=[...document.querySelectorAll('#unitTableBody tr')].find(r=>r.cells[0]&&r.cells[0].innerText.trim()===u);
            o[u]=r?[r.cells[r.cells.length-2].innerText.trim(), r.cells[r.cells.length-1].innerText.trim()]:null}return o}""")
        pm.screenshot(path=os.path.join(shots, 'K8.png'), full_page=True)
        ck('K8', '品包/副總室直間比:API %s、畫面 %s(都要是「-」)' % (found, ui),
           found == {'品包': ('-', '-'), '副總室': ('-', '-')} and ui == {'品包': ['-', '-'], '副總室': ['-', '-']}, (found, ui))

        # ── K9 DS-04 版本狀態 ──
        def open_ds04(pg):
            pg.goto(rh.base + '/ds04'); pg.wait_for_selector('#selVersion', timeout=30000); settle(pg)
        open_ds04(pm)
        opts = pm.evaluate("[...document.querySelectorAll('#selVerStatus option')].map(o=>o.value)")
        vis0 = pm.evaluate("(()=>{const s=document.getElementById('selVerStatus');return s?{shown:s.style.display!=='none', v:s.value}:null})()")
        nlog0 = rw("SELECT COUNT(*) FROM ds04_edit_log WHERE action='version_status'")[0][0]
        pm.evaluate("document.getElementById('toast').style.display='none'")
        pm.select_option('#selVerStatus', '已確認')
        try:
            pm.wait_for_function("document.getElementById('toast').style.display==='block'", timeout=8000)
            t9 = pm.evaluate("document.getElementById('toast').textContent")
        except Exception:
            t9 = None
        settle(pm)
        db_st = rw("SELECT status FROM ds04_version WHERE id=?", vid)[0][0]
        nlog1 = rw("SELECT COUNT(*) FROM ds04_edit_log WHERE action='version_status'")[0][0]
        open_ds04(pm); v_re = pm.evaluate("document.getElementById('selVerStatus').value")
        pm.screenshot(path=os.path.join(shots, 'K9.png'), full_page=False)
        ck('K9', '三態下拉 %s、起始 %s;選已確認 → 提示「%s」、庫裡 %s、留痕 %d → %d;重開頁 %s' % (opts, vis0, t9, db_st, nlog0, nlog1, v_re),
           opts == ['未確認', '已確認', '已鎖定'] and vis0 == {'shown': True, 'v': '未確認'} and t9 and '已確認' in t9 and '失敗' not in t9
           and db_st == '已確認' and nlog1 == nlog0 + 1 and v_re == '已確認', (opts, vis0, t9, db_st, nlog0, nlog1, v_re))

        # ── 三層 ──
        pv = login('viewer'); open_ds04(pv)
        vv = pv.evaluate("(()=>{const s=document.getElementById('selVerStatus');return s?s.style.display:'(沒有)'})()")
        ck('L1', '入口:viewer 在 DS-04 看不到狀態下拉(display=%s)' % vv, vv in ('none', '(沒有)'), vv)
        pe = login('editor')
        api = lambda pg, body: pg.evaluate("async(b)=>{const r=await fetch('/api/ds04/version/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});let j=null;try{j=await r.json()}catch(e){};return {s:r.status,j:j}}", body)
        before = rw("SELECT id, status FROM ds04_version ORDER BY id")
        s_v = api(pv, {'version_id': vid, 'status': '已鎖定'})['s']
        s_e = api(pe, {'version_id': vid, 'status': '已鎖定'})['s']
        bad = api(pm, {'version_id': vid, 'status': '亂填'})
        after = rw("SELECT id, status FROM ds04_version ORDER BY id")
        ck('L2', 'API:viewer %s、editor %s(要 403);manager 送「亂填」→ %s;三次都沒動庫' % (s_v, s_e, bad['j']),
           s_v == 403 and s_e == 403 and bad['j'] and bad['j'].get('ok') is False and before == after, (s_v, s_e, bad, before == after))
        db_prev2 = rw("SELECT month, headcount FROM bianche_dept_hc WHERE dept='OCS' AND group_name='自動化／倉庫' ORDER BY month")
        ck('L3', '回頭查庫:版本狀態欄存在(M063)且本版 = 已確認;自動化/倉庫 只有 %s 一列 = 7(%s)' % (prev_m, db_prev2),
           'status' in [r[1] for r in rw("PRAGMA table_info(ds04_version)")] and db_st == '已確認' and db_prev2 == [(prev_m, 7.0)], (db_st, db_prev2))
        br.close()
    return res


def main():
    modes = list(MODES.items())
    if len(sys.argv) > 1 and sys.argv[1] == '--only-pos':
        modes = modes[:1]
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, (extra, subs, red) in modes:
        print('=' * 60); print('【%s】' % name)
        try:
            res = run(name, extra, subs)
        except Exception as ex:
            print('  ✗ 中斷:%s: %s' % (ex.__class__.__name__, str(ex)[:400])); res = [('中斷', False, str(ex)[:300])]
        fails = [r[0] for r in res if not r[1]]
        if red is None:
            verdict[name] = not fails; base_obs = RF.observations(res)
        else:   # 紅向框架:被測觀測值要跟正向不同才算數(破壞確實改變了被測行為)
            v = RF.judge(name, red, base_obs, res); VERDICTS.append(v); print('  ' + v.line())
            verdict[name] = v.counted
        print('  → 沒過:', fails or '無')
    print('=' * 60)
    for k, v in verdict.items():
        print(('[OK] ' if v else '[X]  ') + k)
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if all(verdict.values()) else 1)


if __name__ == '__main__':
    main()
