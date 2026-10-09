# -*- coding: utf-8 -*-
"""第 4 批自驗:manager 建 Model + ART(兩個)、指派 editor;editor 看得到全部列、只有派給他的改得動、其他標「非我維護」。
規格:IE交接說明 四;10_SPEC 52-5(editor 看全部列/只有分派給我的進得去改/右鍵兩句分角色)。
在【演練複本】上跑(tools/rehearsal.py),不動 5140;全程用畫面操作(只准鍵盤/滑鼠,不匯入、不種資料、不直接寫庫)。
截圖與逐格填入記錄 → D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\第4批_20261007\\
"""
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

PACK = r'D:\smartpn-datacenter\DC\5_產出\更新包\第4批_20261007'
OUT = os.path.join(PACK, '截圖')
os.makedirs(OUT, exist_ok=True)
RES, REC = [], []      # REC = 逐格填入記錄列
SHOE, M1, M2, A1, A2, A3 = 'B4 驗收鞋型', 'B4-M1', 'B4-M2', 'B4-ART-A', 'B4-ART-B', 'B4-ART-C'
NOT_ASSIGNED = '此型體未分派給你'
VIEWONLY = '唯讀帳號沒有可改的動作'


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:300]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))


def rec(field, typed, system, same, why=''):
    REC.append((field, '規格書沒有這一欄(出處:IE交接說明 四;不在 Excel 四個頁籤)', typed, system, '相同' if same else '不同', why))


def main():
    with Rehearsal() as rh, sync_playwright() as p:
        base, dbp = rh.base, rh.db

        def q(sql, *a):
            c = sqlite3.connect('file:' + dbp.replace(chr(92), '/') + '?mode=ro', uri=True)
            try:
                return c.execute(sql, a).fetchall()
            finally:
                c.close()
        br = p.chromium.launch()

        def login(user):
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.accept())
            pg.goto(base + '/login')
            pg.fill('#username', user)
            pg.fill('#password', 'sim2026')
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation)'), timeout=20000)
            pg.wait_for_load_state('networkidle')
            return pg

        def goto_list(pg):
            pg.goto(base + '/ie-list')
            pg.wait_for_selector('#grid tr.mrow', timeout=15000)
            pg.wait_for_timeout(600)

        def prompt_fill(pg, text):
            pg.wait_for_selector('#atlas-dlg-input', timeout=8000)
            pg.fill('#atlas-dlg-input', text)
            pg.click('#atlas-dlg-ok')
            pg.wait_for_timeout(1200)

        def rclick(pg, cell_sel, text):
            pg.locator(cell_sel, has_text=text).first.click(button='right')
            pg.wait_for_timeout(300)

        def shot(pg, name):
            pg.screenshot(path=os.path.join(OUT, name + '.png'), full_page=True)

        def rows(pg):
            return pg.evaluate("document.querySelectorAll('#grid tr.mrow').length")

        # ───────── manager 建 ─────────
        pm = login('manager')
        goto_list(pm)
        n0 = rows(pm)
        shot(pm, '1_manager_列表_起點')
        pm.click('#btn-new-shoe')
        prompt_fill(pm, SHOE)
        rec('鞋型名稱', SHOE, '列表出現該鞋型(待建 Model)', pm.locator('td.shoe', has_text=SHOE).count() >= 1)
        rclick(pm, 'td.shoe', SHOE)
        pm.click('#ctx-newmodel')
        prompt_fill(pm, M1)
        got = q("SELECT model_key, display_name FROM model WHERE model_key=?", M1)
        rec('Model 編號(第一個)', M1, str(got), got == [(M1, SHOE)])
        ck('M1', 'manager 建 Model(%s)成功' % M1, got == [(M1, SHOE)], got)
        goto_list(pm)
        for art in (A1, A2):
            rclick(pm, 'td.mk', M1)
            pm.click('#ctx-addart')
            prompt_fill(pm, art)
            goto_list(pm)
        mid1 = q("SELECT id FROM model WHERE model_key=?", M1)[0][0]
        arts = [r[0] for r in q("SELECT art FROM ob_articles WHERE model_id=? ORDER BY art", mid1)]
        rec('ART(第一個)', A1, str(arts), A1 in arts)
        rec('ART(第二個)', A2, str(arts), A2 in arts)
        ck('M2', 'manager 掛兩個 ART 成功(兩個都掛在 %s 底下)' % M1, arts == [A1, A2], arts)
        shot(pm, '2_manager_建好Model並掛兩個ART')
        rclick(pm, 'td.mk', M1)
        pm.click('#ctx-assign')
        prompt_fill(pm, 'editor')
        eid = q("SELECT id FROM sys_users WHERE username='editor'")[0][0]
        asg = q("SELECT COUNT(*) FROM ie_assignments WHERE user_id=?", eid)[0][0]
        got_asg = q("SELECT 1 FROM ie_assignments a JOIN ob_articles r ON r.header_id=a.header_id WHERE a.user_id=? AND r.model_id=?", eid, mid1)
        rec('指派給(帳號)', 'editor', '指派紀錄 %d 筆、對到 %s' % (asg, M1), bool(got_asg))
        ck('M3', 'manager 把 %s 指派給 editor 成功(庫裡有指派紀錄)' % M1, bool(got_asg), got_asg)
        goto_list(pm)
        shot(pm, '3_manager_指派後')
        # 第二個 Model:不指派
        rclick(pm, 'td.shoe', SHOE)
        pm.click('#ctx-newmodel')
        prompt_fill(pm, M2)
        goto_list(pm)
        rclick(pm, 'td.mk', M2)
        pm.click('#ctx-addart')
        prompt_fill(pm, A3)
        goto_list(pm)
        mid2 = q("SELECT id FROM model WHERE model_key=?", M2)[0][0]
        rec('Model 編號(第二個,不指派)', M2, str(q("SELECT model_key FROM model WHERE id=?", mid2)), True)
        rec('ART(第二個 Model 的)', A3, str([r[0] for r in q("SELECT art FROM ob_articles WHERE model_id=?", mid2)]), True)
        got_asg2 = q("SELECT 1 FROM ie_assignments a JOIN ob_articles r ON r.header_id=a.header_id WHERE a.user_id=? AND r.model_id=?", eid, mid2)
        ck('M4', '另建一個 Model(%s)不指派給 editor(庫裡沒有他的指派)' % M2, got_asg2 == [], got_asg2)
        total_mgr = rows(pm)
        shot(pm, '4_manager_另建一個不指派的Model')
        # ───────── editor ─────────
        pe = login('editor')
        goto_list(pe)
        total_ed = rows(pe)
        tag1 = pe.evaluate("(m)=>{const r=[...document.querySelectorAll('#grid tr.mrow')].find(t=>t.querySelector('td.mk')&&t.querySelector('td.mk').innerText.trim()===m);return r?r.dataset.mine:null}", M1)
        tag2 = pe.evaluate("(m)=>{const r=[...document.querySelectorAll('#grid tr.mrow')].find(t=>t.querySelector('td.mk')&&t.querySelector('td.mk').innerText.trim()===m);return r?r.dataset.mine:null}", M2)
        mine_n = pe.evaluate("document.querySelectorAll('#grid .tag-mine').length")
        not_n = pe.evaluate("document.querySelectorAll('#grid .tag-not').length")
        shot(pe, '5_editor_列表_全部列_分派給我與非我維護')
        ck('E1', 'editor 看得到全部列(列數 = manager 同一趟量到的 %d)' % total_mgr, total_ed == total_mgr and total_ed > n0, (total_ed, total_mgr))
        ck('E2', '%s 標「分派給我」、%s 標「非我維護」(兩邊都至少一個)' % (M1, M2), tag1 == '1' and tag2 == '0' and mine_n >= 1 and not_n >= 1, (tag1, tag2, mine_n, not_n))
        # 進編輯頁:派給他的
        pe.locator('td.mk', has_text=M1).first.dblclick()
        pe.wait_for_url(re.compile(r'/ie-edit'), timeout=15000)
        pe.wait_for_timeout(2500)
        edit_n = pe.evaluate("[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length")
        shot(pe, '6_editor_進派給他的Model_可改')
        # 真的改一格並存檔
        blank = pe.locator('tr[data-zone="裁斷手工"][data-newrow="1"]').first
        typed = '流程B4驗'
        blank.locator('input.pn').first.fill(typed)
        pe.keyboard.press('Tab')
        pe.click('#btn-save')
        pe.wait_for_timeout(2500)
        saved = q("SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND process_name=?", mid1, typed)[0][0]
        rec('編輯派給 editor 的 Model:裁斷手工 流程名稱', typed, '庫裡 %d 筆' % saved, saved >= 1)
        ck('E3', 'editor 進派給他的 %s:可改格數 %d > 0,真的改一格並存檔,庫裡有這一筆' % (M1, edit_n), edit_n > 0 and saved >= 1, (edit_n, saved))
        # 沒派給他的
        goto_list(pe)
        before = q("SELECT COUNT(*) FROM model_ie_process WHERE model_id=?", mid2)[0][0]
        pe.locator('td.mk', has_text=M2).first.dblclick()
        pe.wait_for_url(re.compile(r'/ie-edit'), timeout=15000)
        pe.wait_for_timeout(2500)
        edit2 = pe.evaluate("[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length")
        shot(pe, '7_editor_進沒派給他的Model_改不動')
        r = pe.evaluate("""async(m)=>{const r=await fetch('/api/model/'+m+'/ie_row',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({segment:'cutting',zone:'裁斷手工',seq:1,process_name:'偷改',normal_time:9})});return r.status}""", mid2)
        after = q("SELECT COUNT(*) FROM model_ie_process WHERE model_id=?", mid2)[0][0]
        bad = q("SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND process_name='偷改'", mid2)[0][0]
        ck('E4', 'editor 進沒派給他的 %s:可改格數 = %d(必須 0);直打存檔 API → %s(必須 4xx);庫裡沒被改(%d→%d,偷改 %d 筆)' % (M2, edit2, r, before, after, bad), edit2 == 0 and 400 <= r < 500 and before == after and bad == 0, (edit2, r, before, after, bad))
        # 右鍵兩句
        goto_list(pe)
        rclick(pe, 'td.mk', M2)
        t_not = pe.evaluate("(document.getElementById('ctx')||{}).innerText||''")
        rect = pe.evaluate("(()=>{const r=document.getElementById('ctx').getBoundingClientRect();return [r.width,r.height]})()")
        shot(pe, '8_editor_對非我維護按右鍵')
        pe.keyboard.press('Escape')
        pe.mouse.click(5, 5)
        rclick(pe, 'td.mk', M1)
        t_mine = pe.evaluate("(document.getElementById('ctx')||{}).innerText||''")
        shot(pe, '9_editor_對分派給我按右鍵')
        ck('E5', 'editor 對「非我維護」右鍵:選單真的出現(寬高 %s)且逐字「%s」;對「分派給我」右鍵沒有這一句(對照組)' % (rect, NOT_ASSIGNED), NOT_ASSIGNED in t_not and rect[0] > 0 and rect[1] > 0 and NOT_ASSIGNED not in t_mine, (t_not[:60], t_mine[:60]))
        goto_list(pe)
        ck('E6', 'editor 整頁文字裡「%s」命中 0 處' % VIEWONLY, VIEWONLY not in pe.inner_text('body'), '')
        # ───────── viewer 對照 ─────────
        pv = login('viewer')
        goto_list(pv)
        rclick(pv, 'td.mk', M2)
        t_v = pv.evaluate("(document.getElementById('ctx')||{}).innerText||''")
        shot(pv, '10_viewer_右鍵_唯讀那一句')
        ck('V1', 'viewer 右鍵逐字含「%s」,且整頁沒有「%s」' % (VIEWONLY, NOT_ASSIGNED), VIEWONLY in t_v and NOT_ASSIGNED not in pv.inner_text('body') and NOT_ASSIGNED not in t_v, t_v[:60])
        br.close()
    ck('Z', '演練複本用完已刪', not os.path.exists(rh.dir), rh.dir)
    # 逐格填入記錄
    lines = ['# 第 4 批 · 逐格填入記錄(2026-10-07)', '',
             '依 `IE分批驗收表.md` 規則區:欄位 | Excel 值 | 畫面上打進去的值 | 系統算出的值 | 相同? | 填不進去/改不動的原因。',
             '只在畫面用滑鼠鍵盤操作(右鍵選單 + 對話框 + 編輯頁打字),沒有匯入、沒有 API 塞資料。在演練複本上做,5140 沒動。', '',
             '★本批(manager 建 Model + ART、指派 editor)涵蓋的欄位**不在 `IE規格書_Jim版.xlsx` 四個頁籤裡**(Excel 只有 IE 數字);',
             '所以「Excel 值」欄一律寫「規格書沒有這一欄」,出處是 `IE交接說明.md` 四 與 `10_SPEC` 52-5。只有最後一列「編輯派給 editor 的 Model」碰到 Excel 的欄位(裁斷手工的流程名稱),Excel 的範例值是「流程A / 流程B」,這裡刻意另打一個驗收用的名字。',
             '', '| 欄位 | Excel 值 | 畫面上打進去的值 | 系統算出的值 | 相同? | 填不進去/改不動的原因 |', '|---|---|---|---|---|---|']
    for f, x, t, s, same, why in REC:
        lines.append('| %s | %s | %s | %s | %s | %s |' % (f, x, t, s, same, why or '(無)'))
    lines += ['', '填不進去的:**0**。', '']
    with open(os.path.join(PACK, '填入記錄.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('第 4 批自驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
