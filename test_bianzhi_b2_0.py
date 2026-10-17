# -*- coding: utf-8 -*-
"""編制表 72 格 · 第二批第 0 條(中樞新增,最優先):輸入格空白存成 0 → 空白要存成空值、畫面顯示「未填」、失焦自動存檔保留未填。
依據:v3 各分頁 A4「【無底色】= 真檔是手填值(★手填格空著的就是空著)」、⑨QC A3「0 與空白意義不同」;Jim 2026-10-12「第一優先是資料正確性,就是防呆」。
演練複本上跑(不動 5140),manager 在畫面上逐格操作:
  Z1 總計:CSA 編制填 46 → D11 = 46;清空 → 庫裡 headcount = NULL、那一格顯示「未填」、D11 回到「從沒填過」的值
  Z2 OCS:自動化 倉庫 填 12 → 清空 → 庫裡那一列不見、畫面那格空白顯示「未填」、自動化小計不含它
  Z3 失焦:游標經過一個空白格就離開(沒打字)→ 庫裡不多出任何一筆
  Z4 月度:本月平均LC 填 160.46 → 清空 → 庫裡那格不見、輸入格顯示「未填」、本月預計效率顯示「—」
紅向 R0:攔截頁面把「空白送 null」改回「空白送 0」→ Z1 翻紅(庫裡變 0、那一格顯示 0)
用法:python test_bianzhi_b2_0.py
"""
import os, re, sqlite3, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402  紅向框架(第十六項第 1 件)

SHOTS = os.environ.get('B20_SHOTS') or os.path.join(tempfile.gettempdir(), 'bz_b20_shots')
MONTH = '2026-06'


def run(mode):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))

    shots = os.path.join(SHOTS, mode); os.makedirs(shots, exist_ok=True)
    with Rehearsal() as rh, sync_playwright() as p:
        def rw(sql, *a):
            c = sqlite3.connect(rh.db)
            try:
                r = c.execute(sql, a).fetchall(); c.commit(); return r
            finally:
                c.close()
        rw("UPDATE ds04_version SET is_current=0")
        vid = rw("INSERT INTO ds04_version(name,working_days,daily_hours,created_at,created_by,is_current) VALUES('B2驗收版',22,8,datetime('now'),'b2',1) RETURNING id")[0][0]
        rw("INSERT INTO ds04_orders(dept,lean,model_name,art,order_no,qty,is_deleted,version_id,created_at) VALUES('CSA','1A',?,?,'B2-ORD-1',700000,0,?,datetime('now'))", rh.shoe, rh.art, vid)
        # (第三批第 11 條起編制沒填不再預設成合計;下面這行 Model MP 保留,只影響舊 Model 欄)
        rw("UPDATE model SET cutting_mp=9, stitching_mp=15, assembly_mp=21 WHERE id=?", rh.model)
        br = p.chromium.launch()
        pg = br.new_page(viewport={'width': 1600, 'height': 1000})
        if mode == '紅向R0_空白改回送0':
            def fix(route):
                r = route.fetch(); t = RF.replace_n(r.text(), 'isNaN(val)?null:val', 'isNaN(val)?0:val', r.text().count('isNaN(val)?null:val') or 1)
                route.fulfill(response=r, body=t)
            pg.route(re.compile(r'/bianche(\?.*)?$'), fix)
        pg.goto(rh.base + '/login'); pg.fill('#username', 'manager'); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
        pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)

        def open_bz():
            pg.goto(rh.base + '/bianche'); pg.wait_for_selector('#monthlyPanel table', timeout=30000); pg.wait_for_timeout(1500)

        def settle():
            try:
                pg.wait_for_load_state('networkidle', timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(1200)

        def fill_blur(loc, val):
            loc.click(); loc.fill(str(val)); pg.locator('body').click(position={'x': 5, 'y': 5}); settle()

        def d_this(unit):
            return pg.evaluate("""(u)=>{const r=[...document.querySelectorAll('tr')].find(r=>r.cells.length>3&&r.cells[0].innerText.trim()===u);
                return r? r.cells[2].innerText.trim():null}""", unit)

        def monthly(label):
            return pg.evaluate("""(l)=>{const r=[...document.querySelectorAll('#monthlyPanel tr')].find(r=>r.cells[0]&&r.cells[0].innerText.trim()===l);
                if(!r) return null; const i=r.cells[1].querySelector('input'); return i?{v:i.value,ph:i.placeholder}:{v:r.cells[1].innerText.trim()}}""", label)

        open_bz()
        base_d11 = d_this('CSA')
        csa = lambda: pg.locator('#csaDetailContainer input[onblur^="saveBianzhi"]').first
        fill_blur(csa(), 46); open_bz(); d46 = d_this('CSA')
        fill_blur(csa(), ''); open_bz(); d_clear = d_this('CSA'); v_clear = csa().evaluate("i=>({v:i.value, ph:i.placeholder})")
        db_hc = rw("SELECT headcount FROM bianzhi_group_manual WHERE month=?", MONTH)
        pg.screenshot(path=os.path.join(shots, 'Z1.png'), full_page=False)
        # ★第三批第 11 條起:編制沒填不再拿合計(45)當預設 → 「從沒填過」的 D11 就是 0;
        #   「存 NULL」與「存 0」改用庫裡的值與那一格的顯示分開(NULL → 空白顯示「未填」;存 0 → 顯示 0)
        ck('Z1', '總計:CSA 編制 46 → D11 = 46;清空 → 庫裡 NULL、那一格空白顯示「未填」(%s)、D11 回到從沒填過的值(%s)' % (v_clear, base_d11),
           d46 == '46' and d_clear == base_d11 and db_hc and db_hc[0][0] is None and v_clear == {'v': '', 'ph': '未填'}, (base_d11, d46, d_clear, db_hc, v_clear))
        # Z2 OCS
        pg.click('button.unit-tab[data-tab="OCS"]'); pg.wait_for_timeout(600)
        inp = lambda: pg.locator('#deptDetail-OCS input[onblur*="\'自動化\',\'倉庫\',\'this\'"]').first
        fill_blur(inp(), 12)
        open_bz(); pg.click('button.unit-tab[data-tab="OCS"]'); pg.wait_for_timeout(600)
        fill_blur(inp(), '')
        open_bz(); pg.click('button.unit-tab[data-tab="OCS"]'); pg.wait_for_timeout(600)
        v = inp().evaluate("i=>({v:i.value, ph:i.placeholder})")
        rows = rw("SELECT COUNT(*) FROM bianche_dept_hc WHERE dept='OCS' AND month=? AND group_name='自動化／倉庫'", MONTH)[0][0]
        sub = pg.evaluate("(()=>{const r=document.querySelector('#deptDetail-OCS tr.unit-subtotal[data-unit=\"自動化\"]');return r?r.querySelector('[data-col=this]').innerText.trim():null})()")
        pg.screenshot(path=os.path.join(shots, 'Z2.png'), full_page=False)
        ck('Z2', 'OCS:自動化 倉庫 12 → 清空 → 庫裡那一列不見、那格空白顯示「未填」、自動化小計 0', v == {'v': '', 'ph': '未填'} and rows == 0 and sub == '0', (v, rows, sub))
        # Z3 失焦不寫
        n0 = rw("SELECT COUNT(*) FROM bianche_dept_hc")[0][0]
        for g in ('同材共裁1,2組', '自動裁斷1,2組', '鞋墊手工組'):
            l = pg.locator('#deptDetail-OCS input[onblur*="\'自動化\',\'%s\',\'this\'"]' % g).first
            l.click(); pg.locator('body').click(position={'x': 5, 'y': 5}); settle()
        n1 = rw("SELECT COUNT(*) FROM bianche_dept_hc")[0][0]
        ck('Z3', '失焦:游標經過三個空白格就離開(沒打字)→ 庫裡筆數不變(%d → %d)' % (n0, n1), n0 == n1, (n0, n1))
        # Z4 月度
        open_bz()
        li = lambda: pg.locator('#monthlyPanel tr', has=pg.locator('td', has_text=re.compile('^本月平均LC$'))).locator('input').first
        fill_blur(li(), '160.46'); open_bz()
        fill_blur(li(), ''); open_bz()
        m_lc = monthly('本月平均LC'); m_eff = monthly('本月預計效率')
        db_lc = rw("SELECT COUNT(*) FROM bianzhi_monthly_manual WHERE month=? AND key='avg_lc'", MONTH)[0][0]
        pg.screenshot(path=os.path.join(shots, 'Z4.png'), full_page=True)
        ck('Z4', '月度:本月平均LC 160.46 → 清空 → 庫裡那格不見、輸入格顯示「未填」、本月預計效率「—」', m_lc == {'v': '', 'ph': '未填'} and db_lc == 0 and m_eff and m_eff.get('v') == '—', (m_lc, db_lc, m_eff))
        br.close()
    return res


def main():
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, red in (('正向', None), ('紅向R0_空白改回送0', 'Z1')):
        print('=' * 60); print('【%s】' % name)
        try:
            res = run(name)
        except Exception as ex:
            print('  ✗ 中斷:%s' % str(ex)[:300]); res = [('中斷', False, str(ex)[:300])]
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
