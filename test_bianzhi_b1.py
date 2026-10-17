# -*- coding: utf-8 -*-
"""編制表 72 格 · 第一批驗收(工單_20261017_編制表72格分批修正 第一批;M2 v3 條號已填進工單)—— 演練複本上跑,不動 5140。
逐格填入一律在畫面上(manager);複本裡只造前提:DS-04 現用版(22×8)+ 兩筆合成訂單(700,000 + 28,043)。

  F3 本月預計效率:A5 那組輸入(① 只有品包 125、22×8=176h、LC 160.46、發外 108234.38451、扣減 20000、總量 728,043)→ 畫面 454.83%;
     另三個效率類(達80%直工、本月實際效率、預計總工時)照公式獨立重算比對,不得動到
  F2 區塊A 直工-本月 連動,四個單位都測:CSA 明細編制填 46 → D11 = 46;大底課 / 自動化 / 電腦針車 在 OCS 分頁逐格填 →
     D12 = 50 − 5 − 7 = 38、D13 = 177 − 6 − 12 = 159、D14 = 201 − 18 − 15 = 168;四格都不是輸入格(公式)
  F1 同名組各自獨立:自動化 保全技術組 6 / 電腦針車 15、自動化 倉庫 12 / 電腦針車 18、組底配套 配套組 7 / 印刷 15 —— 改其中一組另一組不動;
     OCS 總數 = 各組相加一次;庫裡三組各存兩筆(「單位／組名」)
  F4 各單位小計:OCS 五個單位(大底課=大底課+組底配套、自動化、電腦針車、印刷高周波、設備工程)+ RB + QC 都有小計列,= 該單位各列相加
  L 三層:入口(viewer 看得到小計但所有輸入格 disabled;D11~D14 對 manager 也不是輸入格)/ API(viewer、editor 寫 dept_hc → 403;
     同名組不帶單位 → 回錯且庫不動)/ 回頭查庫(上述各值逐筆在庫)
紅向(複本伺服器裡臨時換掉一處,原始碼一字不動):R1 同名組不分單位 → F1 翻紅;R2 D12~D14 不算 → F2 翻紅;
  R3 預計效率分母再減 14,400 → F3 翻紅;R4 前端不畫單位小計 → F4 翻紅
用法:python test_bianzhi_b1.py
"""
import json, os, re, sqlite3, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402  紅向框架(第十六項第 1 件)

SHOTS = os.environ.get('B1Z_SHOTS') or os.path.join(tempfile.gettempdir(), 'bz_b1_shots')
MONTH = '2026-06'
RED = {
    '紅向R1_同名組不分單位': ("import database as _d\n"
                         "def _k(dept):\n"
                         "    to, fr = {}, {}\n"
                         "    for s, gs in _d.DEPT_GROUPS.get(dept, []):\n"
                         "        for g in gs: to[(s, g)] = g; fr[g] = (s, g)\n"
                         "    return to, fr\n"
                         "_d._dept_group_keys = _k\n", 'F1'),
    '紅向R2_D12至D14不算': ("import database as _d\n_d.UNIT_DIRECT_FORMULA = {}\n", 'F2'),
    '紅向R3_分母再減14400': ("import sys as _s\n_A = _s.modules['app']\n_o = _A.db.get_bianzhi_summary\n"
                         "def _g(month):\n    r = _o(month)\n    m = r.get('monthly') or {}\n"
                         "    if m.get('planned_eff') and m.get('total_manhours') is not None:\n"
                         "        den = m['total_manhours'] + (m.get('external_hours') or 0) - (m.get('deduct_hours') or 0) - 14400\n"
                         "        m['planned_eff'] = round((m['avg_lc'] / 233 * m['total_qty']) / den, 4)\n"
                         "    return r\n_A.db.get_bianzhi_summary = _g\n", 'F3'),
    '紅向R4_前端不畫小計': ('', 'F4'),
}


def run(mode, extra=''):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:500]))

    shots = os.path.join(SHOTS, mode)
    os.makedirs(shots, exist_ok=True)
    with Rehearsal(extra_code=extra) as rh, sync_playwright() as p:
        def rw(sql, *a):
            c = sqlite3.connect(rh.db)
            try:
                r = c.execute(sql, a).fetchall(); c.commit(); return r
            finally:
                c.close()
        # 前提(複本):DS-04 現用版 22×8 + 兩筆合成訂單
        rw("UPDATE ds04_version SET is_current=0")
        vid = rw("INSERT INTO ds04_version(name,working_days,daily_hours,created_at,created_by,is_current) VALUES('B1驗收版',22,8,datetime('now'),'b1',1) RETURNING id")[0][0]
        for no, q in (('B1-ORD-1', 700000), ('B1-ORD-2', 28043)):
            rw("INSERT INTO ds04_orders(dept,lean,model_name,art,order_no,qty,is_deleted,version_id,created_at) VALUES('CSA','1A',?,?,?,?,0,?,datetime('now'))", rh.shoe, rh.art, no, q, vid)
        br = p.chromium.launch()

        def login(user):
            pg = br.new_page(viewport={'width': 1600, 'height': 1000})
            pg.on('dialog', lambda d: d.accept())
            if mode == '紅向R4_前端不畫小計':
                def fix(route):
                    r = route.fetch(); t = r.text()
                    t = RF.replace_once(t, "for(const u of (subAfter[sec.section]||[])){", "for(const u of ([])){")
                    route.fulfill(response=r, body=t)
                pg.route(re.compile(r'/bianche(\?.*)?$'), fix)
            pg.goto(rh.base + '/login')
            pg.fill('#username', user); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
            return pg

        def open_bz(pg):
            pg.goto(rh.base + '/bianche')
            pg.wait_for_selector('#monthlyPanel table', timeout=30000)
            pg.wait_for_timeout(1500)

        def settle(pg):
            try:
                pg.wait_for_load_state('networkidle', timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(1200)

        def fill_blur(pg, loc, val):
            loc.click(); loc.fill(str(val)); loc.press('Tab'); settle(pg)

        def unit_row(pg, unit):
            return pg.locator('table tr', has=pg.locator('td.left', has_text=re.compile('^%s$' % re.escape(unit)))).first

        def unit_direct_this(pg, unit):
            return pg.evaluate("""(u)=>{const rows=[...document.querySelectorAll('tr')].filter(r=>r.cells.length>3&&r.cells[0].innerText.trim()===u);
                if(!rows.length) return null; const c=rows[0].cells[2]; const i=c.querySelector('input'); return {txt:(i?i.value:c.innerText).trim(), is_input:!!i};}""", unit)

        def monthly(pg, label):
            return pg.evaluate("""(l)=>{const r=[...document.querySelectorAll('#monthlyPanel tr')].find(r=>r.cells[0]&&r.cells[0].innerText.trim()===l);
                if(!r) return null; const i=r.cells[1].querySelector('input'); return (i?i.value:r.cells[1].innerText).trim();}""", label)

        def monthly_input(pg, label):
            return pg.locator('#monthlyPanel tr', has=pg.locator('td', has_text=re.compile('^%s$' % re.escape(label)))).locator('input').first

        def dept_input(pg, unit, section, group, which):
            return pg.locator('#deptDetail-%s input[onblur*="\'%s\',\'%s\',\'%s\'"]' % (unit, section, group, which)).first

        pm = login('manager'); open_bz(pm)
        # ── F3 本月預計效率(A5 那組輸入)──
        # 第二批第 7 條起:本月進度表總量改手填(a1 §區塊C N2「手工(從進度表帶入)」),畫面填 728,043
        fill_blur(pm, monthly_input(pm, '本月進度表總量'), '728043')
        fill_blur(pm, monthly_input(pm, '本月平均LC'), '160.46')
        fill_blur(pm, monthly_input(pm, '本月預計發外工時'), '108234.38451')
        fill_blur(pm, monthly_input(pm, '本月預計扣減工時'), '20000')
        fill_blur(pm, monthly_input(pm, '本月實際直工數'), '3207')
        pinbao = unit_row(pm, '品包').locator('td').nth(2).locator('input')
        fill_blur(pm, pinbao, '125')
        open_bz(pm)
        eff = monthly(pm, '本月預計效率'); tq = monthly(pm, '本月進度表總量'); mh = monthly(pm, '預計總工時')
        t80 = monthly(pm, '達80%效率需直工數'); aeff = monthly(pm, '本月實際效率')
        num = 160.46 / 233 * 728043
        exp_eff = num / (125 * 176 + 108234.38451 - 20000)
        exp_t80 = round(((num / 0.8) - 108234.38451 + 20000) / 176)
        exp_aeff = num / (3207 * 176 + 108234.38451 - 20000)
        pm.screenshot(path=os.path.join(shots, 'F3_效率.png'), full_page=True)
        ck('F3', '本月預計效率 = 454.83%%(畫面 %s;總量 %s、預計總工時 %s)' % (eff, tq, mh), eff == '%.2f%%' % (exp_eff * 100) == '454.83%', (eff, tq, mh))
        ck('F3b', '另三個效率類不得動到:達80%%直工 %s(公式 %d)、本月實際效率 %s(公式 %.2f%%)、預計總工時 %s(= 125×176 = 22,000)' % (t80, exp_t80, aeff, exp_aeff * 100, mh),
           t80 == str(exp_t80) and aeff == '%.2f%%' % (exp_aeff * 100) and mh.replace(',', '') == '22000', (t80, aeff, mh))

        # ── F2 區塊A 直工-本月:CSA ──
        csa_inp = pm.locator('#csaDetailContainer input[onblur^="saveBianzhi"]').first
        n_csa = pm.locator('#csaDetailContainer input[onblur^="saveBianzhi"]').count()
        fill_blur(pm, csa_inp, '46')
        open_bz(pm)
        d11 = unit_direct_this(pm, 'CSA')
        # ── OCS 分頁逐格填 ──
        pm.click('button.unit-tab[data-tab="OCS"]'); pm.wait_for_timeout(800)
        ocs_fill = [('大底課', None, 19), ('大底課', None, 19), ('組底配套', '組底倉庫', 5), ('組底配套', '配套組', 7),
                    ('自動化', '同材共裁1,2組', 70), ('自動化', '自動裁斷1,2組', 63), ('自動化', '鞋墊手工組', 26), ('自動化', '保全技術組', 6), ('自動化', '倉庫', 12),
                    ('電腦針車', '折邊', 18), ('電腦針車', '電腦針車', 150), ('電腦針車', '倉庫', 18), ('電腦針車', '保全技術組', 15),
                    ('印刷', '配套組', 15), ('設備工程', '保全', 56), ('設備工程', '西工', 6)]
        daodi = pm.evaluate("[...document.querySelectorAll('#deptDetail-OCS input[onblur*=\"\\'大底課\\'\"][onblur*=\"\\'this\\'\"]')].slice(0,2).map(i=>i.getAttribute('onblur').split(\"','\")[2])")
        k = 0
        for sec, grp, val in ocs_fill:
            if grp is None:
                grp = daodi[k]; k += 1
            pm.click('button.unit-tab[data-tab="OCS"]'); pm.wait_for_timeout(300)
            fill_blur(pm, dept_input(pm, 'OCS', sec, grp, 'this'), val)
        open_bz(pm)
        d = {u: unit_direct_this(pm, u) for u in ('CSA', '大底課', '自動化', '電腦針車')}
        pm.screenshot(path=os.path.join(shots, 'F2_區塊A.png'), full_page=True)
        ck('F2', '區塊A 直工-本月 四個單位都連動:CSA 46 / 大底課 38 / 自動化 159 / 電腦針車 168,四格都不是輸入格(母體:CSA 明細 %d 列可填)' % n_csa,
           n_csa > 0 and {u: v['txt'] for u, v in d.items()} == {'CSA': '46', '大底課': '38', '自動化': '159', '電腦針車': '168'} and not any(v['is_input'] for v in d.values()),
           d)
        # ── F1 同名組各自獨立 ──
        pm.click('button.unit-tab[data-tab="OCS"]'); pm.wait_for_timeout(800)
        vals = pm.evaluate("""()=>Object.fromEntries([...document.querySelectorAll('#deptDetail-OCS input[onblur*="\\'this\\'"]')].map(i=>{const a=i.getAttribute('onblur').split("','");return [a[1]+'|'+a[2], i.value]}))""")
        pairs = {'自動化|保全技術組': '6', '電腦針車|保全技術組': '15', '自動化|倉庫': '12', '電腦針車|倉庫': '18', '組底配套|配套組': '7', '印刷|配套組': '15'}
        got1 = {k2: vals.get(k2) for k2 in pairs}
        total_txt = pm.evaluate("document.getElementById('total-OCS').innerText")
        exp_total = sum(v for _, _, v in ocs_fill)
        keys = dict(rw("SELECT group_name, headcount FROM bianche_dept_hc WHERE dept='OCS' AND month=? AND group_name LIKE '%／%'", MONTH))
        pm.screenshot(path=os.path.join(shots, 'F1_OCS.png'), full_page=True)
        ck('F1', '同名組各自獨立:畫面上 6/15、12/18、7/15 各自保留;OCS 總數 = 各組相加一次(%d);庫裡六筆「單位／組名」' % exp_total,
           got1 == pairs and str(exp_total) in total_txt.replace(',', '') and {k2: int(v) for k2, v in keys.items()} == {'自動化／保全技術組': 6, '電腦針車／保全技術組': 15, '自動化／倉庫': 12, '電腦針車／倉庫': 18, '組底配套／配套組': 7, '印刷／配套組': 15},
           (got1, total_txt, keys))
        # 改其中一組,另一組不動
        fill_blur(pm, dept_input(pm, 'OCS', '電腦針車', '保全技術組', 'this'), 20)
        open_bz(pm); pm.click('button.unit-tab[data-tab="OCS"]'); pm.wait_for_timeout(800)
        v2 = pm.evaluate("""()=>Object.fromEntries([...document.querySelectorAll('#deptDetail-OCS input[onblur*="\\'this\\'"]')].map(i=>{const a=i.getAttribute('onblur').split("','");return [a[1]+'|'+a[2], i.value]}))""")
        ck('F1b', '改電腦針車 保全技術組 15→20,自動化 保全技術組仍是 6', v2.get('電腦針車|保全技術組') == '20' and v2.get('自動化|保全技術組') == '6', (v2.get('電腦針車|保全技術組'), v2.get('自動化|保全技術組')))
        fill_blur(pm, dept_input(pm, 'OCS', '電腦針車', '保全技術組', 'this'), 15)
        # ── F4 各單位小計 ──
        open_bz(pm)
        sub = {}
        for unit in ('OCS', 'RB', 'QC'):
            pm.click('button.unit-tab[data-tab="%s"]' % unit); pm.wait_for_timeout(600)
            sub[unit] = pm.evaluate("""(u)=>[...document.querySelectorAll('#deptDetail-'+u+' tr.unit-subtotal')].map(r=>({unit:r.dataset.unit, last:r.querySelector('[data-col=last]').innerText.trim(), cur:r.querySelector('[data-col=this]').innerText.trim()}))""", unit)
        pm.click('button.unit-tab[data-tab="OCS"]'); pm.wait_for_timeout(600)
        pm.screenshot(path=os.path.join(shots, 'F4_小計.png'), full_page=True)
        ocs_sub = {x['unit']: x['cur'] for x in sub['OCS']}
        exp_sub = {'大底課': '50', '自動化': '177', '電腦針車': '201', '印刷高周波': '15', '設備工程': '62'}
        ck('F4', '各單位小計列:OCS 五個單位(大底課 50 = 大底課 38 + 組底配套 12、自動化 177、電腦針車 201、印刷高周波 15、設備工程 62)+ RB %d 列 + QC %d 列' % (len(sub['RB']), len(sub['QC'])),
           ocs_sub == exp_sub and len(sub['RB']) >= 1 and len(sub['QC']) >= 1, sub)
        # ── 三層 ──
        pv = login('viewer'); open_bz(pv)
        pv.click('button.unit-tab[data-tab="OCS"]'); pv.wait_for_timeout(800)
        en = pv.evaluate("[...document.querySelectorAll('#deptDetail-OCS input, #csaDetailContainer input, #monthlyPanel input')].filter(i=>!i.disabled).length")
        nsub_v = pv.evaluate("document.querySelectorAll('#deptDetail-OCS tr.unit-subtotal').length")
        ck('L1', '入口:viewer 看得到單位小計(%d 列)、所有輸入格 disabled;D11~D14 對 manager 也不是輸入格(見 F2)' % nsub_v, en == 0 and nsub_v == 5, (en, nsub_v))
        pe = login('editor')
        api = lambda pg, body: pg.evaluate("async(b)=>{const r=await fetch('/api/bianche/dept_hc',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});let j=null;try{j=await r.json()}catch(e){};return {s:r.status,j:j}}", body)
        before = rw("SELECT COUNT(*), COALESCE(SUM(headcount),0) FROM bianche_dept_hc")[0]
        s_v = api(pv, {'dept': 'OCS', 'section': '自動化', 'group': '倉庫', 'month': MONTH, 'headcount': 99})['s']
        s_e = api(pe, {'dept': 'OCS', 'section': '自動化', 'group': '倉庫', 'month': MONTH, 'headcount': 99})['s']
        amb = api(pm, {'dept': 'OCS', 'group': '倉庫', 'month': MONTH, 'headcount': 99})
        after = rw("SELECT COUNT(*), COALESCE(SUM(headcount),0) FROM bianche_dept_hc")[0]
        ck('L2', 'API:viewer、editor 寫 dept_hc → 403;manager 寫同名組「倉庫」不帶單位 → 回錯(ok:false);三次都沒動庫',
           s_v == 403 and s_e == 403 and amb['j'] and amb['j'].get('ok') is False and before == after, (s_v, s_e, amb, before, after))
        csa_db = rw("SELECT headcount FROM bianzhi_group_manual WHERE month=?", MONTH)
        ocs_db = rw("SELECT group_name, headcount FROM bianche_dept_hc WHERE dept='OCS' AND month=? ORDER BY group_name", MONTH)
        nz = {k2: v for k2, v in ocs_db if v}
        exp_db = {daodi[0]: 19, daodi[1]: 19, '組底倉庫': 5, '組底配套／配套組': 7, '同材共裁1,2組': 70, '自動裁斷1,2組': 63, '鞋墊手工組': 26,
                  '自動化／保全技術組': 6, '自動化／倉庫': 12, '折邊': 18, '電腦針車': 150, '電腦針車／倉庫': 18, '電腦針車／保全技術組': 15,
                  '印刷／配套組': 15, '保全': 56, '西工': 6}
        # 其餘列只會是 0:Tab 離開時游標落到下一格、再點別格時那一格失焦就存空白 = 0(頁面既有的失焦即存行為,不在第一批範圍)
        ck('L3', '回頭查庫:CSA 編制 46 在 bianzhi_group_manual;OCS 填過的 16 格逐筆在 bianche_dept_hc(重名組各存一筆「單位／組名」),其餘列都是 0',
           [r[0] for r in csa_db] == [46.0] and {k2: int(v) for k2, v in nz.items()} == exp_db, (csa_db, nz))
        br.close()
    return res


def main():
    modes = [('正向', '', None)] + [(k, v[0], v[1]) for k, v in RED.items()]
    if len(sys.argv) > 1 and sys.argv[1] == '--only-pos': modes = modes[:1]
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, extra, red in modes:
        print('=' * 60); print('【%s】' % name)
        try:
            res = run(name, extra)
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
    for k2, v in verdict.items():
        print(('[OK] ' if v else '[X]  ') + k2)
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if all(verdict.values()) else 1)


if __name__ == '__main__':
    main()
