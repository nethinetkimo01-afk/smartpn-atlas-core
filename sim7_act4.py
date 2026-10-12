# -*- coding: utf-8 -*-
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2】聯動幕中涉及生産目標(tg-out)的比對(歷史腳本,不再當回歸判準;不刪檔、斷言未改)
r"""SIM 七幕 · 第四幕：聯動「改一格追到底」（ORDERS_20260814_1900 S2，★11 項）。

判準＝`01_SPEC_IE_主體.md` 9-3（C-035 併入後的 11 項）＋ `02_GOLDEN_DATASET.md` 三節。
★每一項驗完**還原**再驗下一項，避免累積漂移（工單原文）。
★全程真點真打；讀值一律從畫面 input.value 讀回，不從 API 回應讀。

DOM 錨點（逐字抄自 ie_model_edit.html）：
  分區小計   `span[data-zone-sec]` / `td[data-zone-th]` / `td[data-zone-ac]`   (L1393-1404)
  頁籤合計   `#seg-ie-sec` / `#seg-mp` / `#seg-actual`                          (L1405-1408)
  衍生欄     `:is(input,select).st-out` / `:is(input,select).tg-out` / `:is(input,select).th-out`（readonly＋disabled＋tabindex -1，L584-586）
  post       源頭 `:is(input,select).ps-<key>` / 衍生 `:is(input,select).po-<key>` / 徽章 `.pbadge[data-bk=<key>]`
"""
import hashlib
import sys

import sim7_env as E
from sim7_act2 import close, num, open_seg, read_row, save, type_into

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ACT = '四'


# ── 讀畫面（只讀，不改）──────────────────────────────────────────────────────
def seq_of(pg, zone, name):
    return pg.evaluate("""(a) => {
        const t = document.querySelector('table.zt[data-zone="' + CSS.escape(a.z) + '"]');
        if (!t) return null;
        const rs = Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r => !r.getAttribute('data-newrow'));
        const hit = rs.find(r => Array.from(r.querySelectorAll('input,select'))
            .some(i => i.value === a.n));
        return hit ? hit.getAttribute('data-seq') : (rs.length ? rs[0].getAttribute('data-seq') : null);
    }""", {'z': zone, 'n': str(name)})


def zone_sub(pg, zone):
    """分區小計三個數（IE秒 / 理論 / 實際）。"""
    return pg.evaluate("""(z) => {
        const g = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.trim() : null; };
        return {sec: g('span[data-zone-sec="' + CSS.escape(z) + '"]'),
                th:  g('td[data-zone-th="'  + CSS.escape(z) + '"]'),
                ac:  g('td[data-zone-ac="'  + CSS.escape(z) + '"]')};
    }""", zone)


def seg_sum(pg):
    return pg.evaluate("""() => {
        const g = (id) => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
        return {sec: g('seg-ie-sec'), mp: g('seg-mp'), ac: g('seg-actual')};
    }""")


def model_fp(mid):
    rows = E.qdb('SELECT eolr, segment, zone, seq, COALESCE(part_name,\'\'), '
                 "COALESCE(process_name,''), COALESCE(standard_time,''), "
                 "COALESCE(normal_time,''), COALESCE(allowance_pct,''), "
                 "COALESCE(layers_per_cut,''), COALESCE(qty_per_pair,''), "
                 "COALESCE(cut_per_hour,''), COALESCE(interlock_cut,''), "
                 "COALESCE(actual_operators,'') FROM model_ie_process WHERE model_id=? "
                 'ORDER BY eolr, segment, zone, seq', (mid,))
    return len(rows), hashlib.sha256(
        '|'.join(str(r) for r in rows).encode('utf-8')).hexdigest()[:16]


def cell(pg, zone, seq, cls):
    v = read_row(pg, zone, seq) or {}
    return num(v.get(cls))


def std_of(pg, zone, seq):
    """★標時要讀對欄位:ie_model_edit.html L832-834 逐字
    「標時在**手填分區**是源頭欄(黃底可填),在公式分區才是衍生欄(灰底鎖死)」
    → `if(c==='standard_time' && stdSrc==='manual') m={k:'src'}` ⇒ class 變 `s-standard_time`。
    ★第一輪就踩過:拿 `st-out` 去讀 ATOM,得到 None,差點把「D4 紋風不動」判成紅
      —— 那是**讀錯對象**(鐵則 6),不是產品壞了。"""
    v = read_row(pg, zone, seq) or {}
    got = v.get('st-out')
    if got in (None, ''):
        got = v.get('s-standard_time')
    return num(got)


def clear_cell(pg, row, cls):
    """把一格清空(★Control+A 之後要真的按 Delete;只 type('') 什麼都不會發生)。"""
    loc = row.locator(':is(input,select).%s' % cls)
    # ★★C-741:★同 sim7_act2 —— ★連刀那一格是 `<select>`,★用選的。
    if loc.count() and (loc.first.evaluate('e => e.tagName') or '').upper() == 'SELECT':
        try:
            loc.first.select_option(value=str(val), timeout=4000)
            pg.wait_for_timeout(90)
            return True
        except Exception:
            return False
    if not loc.count():
        return False
    loc.first.click()
    pg.keyboard.press('Control+A')
    pg.keyboard.press('Delete')
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(120)
    return True


# ── 一項一項驗，每項驗完還原 ─────────────────────────────────────────────────
def item1(pg, mid, REC):
    """D1 層數 4→2 → 標時 72 / 目標 50 / 理論 2.4，並追到分區小計→頁籤→CSA→C2B。"""
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D1')
    b_row = read_row(pg, '裁斷機', s) or {}
    b_zone, b_seg = zone_sub(pg, '裁斷機'), seg_sum(pg)
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    type_into(pg, r, 'lay', 2)
    save(pg)
    a_row = read_row(pg, '裁斷機', s) or {}
    a_zone, a_seg = zone_sub(pg, '裁斷機'), seg_sum(pg)
    st, tg, th = num(a_row.get('st-out')), num(a_row.get('tg-out')), num(a_row.get('th-out'))
    d_zone_th = (num(a_zone['th']) or 0) - (num(b_zone['th']) or 0)
    d_seg_mp = (num(a_seg['mp']) or 0) - (num(b_seg['mp']) or 0)
    ok = (close(st, 72) and close(tg, 50) and close(th, 2.4)
          and close(d_zone_th, 1.2, 0.002) and close(d_seg_mp, 1.2, 0.002))
    REC.add(ACT, '4-1 D1層數4→2', '過' if ok else '不過',
            '標時 %s→%s(期望72)／目標 %s→%s(期望50)／理論 %s→%s(期望2.4);'
            '裁斷機小計理論 %s→%s(Δ%+.4f,期望+1.2);裁斷頁籤 MP %s→%s(Δ%+.4f,期望+1.2)'
            % (num(b_row.get('st-out')), st, num(b_row.get('tg-out')), tg,
               num(b_row.get('th-out')), th, b_zone['th'], a_zone['th'], d_zone_th,
               b_seg['mp'], a_seg['mp'], d_seg_mp),
            '' if ok else '系統錯',
            '規格 9-3 第 1 項;★判準追到**分區小計與頁籤合計都動了**,不是只看那一格')
    # 還原
    type_into(pg, r, 'lay', 4)
    save(pg)
    back = cell(pg, '裁斷機', s, 'st-out')
    REC.add(ACT, '4-1 還原', '過' if close(back, 36) else '不過',
            '層數改回 4 → 標時實得 %s(期望 36)' % back, '', '不累積漂移')


def item2(pg, mid, REC):
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D2')
    b = read_row(pg, '裁斷機', s) or {}
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    type_into(pg, r, 'il', 1)
    save(pg)
    a = read_row(pg, '裁斷機', s) or {}
    ok = close(num(a.get('st-out')), 19.2) and close(num(a.get('th-out')), 0.64)
    REC.add(ACT, '4-2 D2連刀2→1', '過' if ok else '不過',
            '標時 %s→%s(期望19.2);理論 %s→%s(期望0.64)'
            % (num(b.get('st-out')), num(a.get('st-out')),
               num(b.get('th-out')), num(a.get('th-out'))),
            '' if ok else '系統錯', '規格 9-3 第 2 項')
    type_into(pg, r, 'il', 2)
    save(pg)
    REC.add(ACT, '4-2 還原', '過' if close(cell(pg, '裁斷機', s, 'st-out'), 9.6) else '不過',
            '連刀改回 2 → 標時實得 %s(期望 9.6)' % cell(pg, '裁斷機', s, 'st-out'), '', '')


def item3(pg, mid, REC):
    open_seg(pg, mid, 'stitching')
    exists = pg.evaluate("""() => !!document.querySelector('table.zt[data-zone="電腦針車"]')""")
    cols = pg.evaluate("""() => {
        const t = document.querySelector('table.zt[data-zone="電腦針車"]');
        if (!t) return null;
        const r = t.querySelector('tbody tr[data-newrow="1"]') || t.querySelector('tbody tr');
        return r ? Array.from(r.querySelectorAll('input,select')).map(i => i.className) : []; }""")
    # ★★C-050（2026-08-15）：這一條先前是**寫死的 `'不過'`** —— 沒有任何條件式，
    #   即使欄位已經在畫面上、值也算得出來，它還是會判紅（恆紅 ＝ 恆綠的反面，
    #   04_GATES 四節：「斷言若從未紅過，它可能根本沒在測東西」）。
    #   ★而且它自己印出來的 class 清單裡**就有** `s-manual_time` —— 訊息與證據互相打臉。
    #   ∴ 改成真的做一次：手工時間 25→35，追到底。
    #   期望（02_GOLDEN 第三節第 3 項 / 01_SPEC 9-3 第 3 項）：
    #     正常 34.6→**44.6**（＝換線芯1.6＋手工35＋換夾板8）
    #     標時 38.06→**49.06**（＝44.6×1.1）  理論 1.269→**1.635**（＝49.06÷30）
    #     ★**總共時間 47.6 不變**（機器佔用 ＝ 換線芯＋換夾板＋機器時間，手工不進）
    if not exists or not cols:
        REC.add(ACT, '4-3 S4手工25→35', '不過',
                '★做不到:分區存在＝%s、可填 class 實得 %s' % (exists, cols), '系統錯',
                '規格 2-4 結構 D 19 欄')
        return
    s4 = seq_of(pg, '電腦針車', 'S4')
    b = read_row(pg, '電腦針車', s4) or {}
    r = pg.locator('table.zt[data-zone="電腦針車"] tr[data-seq="%s"]' % s4)
    typed = type_into(pg, r, 's-manual_time', 35)
    save(pg)
    a = read_row(pg, '電腦針車', s4) or {}
    got = {k: num(a.get(k)) for k in ('d-normal_time', 'st-out', 'th-out',
                                      'd-total_machine_time', 'd-bobbin_change_time')}
    ok = (typed and close(got['d-normal_time'], 44.6) and close(got['st-out'], 49.06)
          and close(got['th-out'], 1.635, 0.001) and close(got['d-total_machine_time'], 47.6))
    REC.add(ACT, '4-3 S4手工25→35', '過' if ok else '不過',
            '手工 25→35(打得進去＝%s);正常 %s→%s(期望 44.6)／標時 %s→%s(期望 49.06)／'
            '理論 %s→%s(期望 1.635);★總共時間 %s→%s(★期望 47.6 **不變**,手工不進機器佔用)'
            % (typed, num(b.get('d-normal_time')), got['d-normal_time'],
               num(b.get('st-out')), got['st-out'],
               num(b.get('th-out')), got['th-out'],
               num(b.get('d-total_machine_time')), got['d-total_machine_time']),
            '' if ok else '系統錯',
            '規格 2-4 結構 D 第 9／11 欄逐字:總共時間 ＝ 換線芯＋換夾板＋機器時間(機器佔用);'
            '★正常時間 ＝ 換線芯＋手工＋換夾板(**機器時間不進**)。'
            '∴ 改手工時間只動正常時間那一條鏈,總共時間必須紋風不動 —— '
            '這一項就是在驗「兩條鏈沒有被接錯」。'
            '★C-050(2026-08-15)把這條衍生鏈接上線;C-050 之二再補前端 recalc 的即時重算。')
    type_into(pg, r, 's-manual_time', 25)
    save(pg)
    bk = num((read_row(pg, '電腦針車', s4) or {}).get('d-normal_time'))
    REC.add(ACT, '4-3 還原', '過' if close(bk, 34.6) else '不過',
            '手工改回 25 → 正常時間實得 %s(期望 34.6)' % bk, '', '不累積漂移')


def item4(pg, mid, REC):
    """S1 寬放 10→40 → 標時 35;★同時 D1=36、D4=7.5 紋風不動（對照組）。"""
    open_seg(pg, mid, 'cutting')
    s1c = seq_of(pg, '裁斷機', 'D1')
    d1_before = cell(pg, '裁斷機', s1c, 'st-out')
    s4c = seq_of(pg, 'ATOM', 'D4')
    d4_before = std_of(pg, 'ATOM', s4c)
    open_seg(pg, mid, 'stitching')
    s = seq_of(pg, '主流', 'S1')
    b = read_row(pg, '主流', s) or {}
    r = pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % s)
    type_into(pg, r, 'ap', 40)
    save(pg)
    a = read_row(pg, '主流', s) or {}
    open_seg(pg, mid, 'cutting')
    d1_after = cell(pg, '裁斷機', s1c, 'st-out')
    d4_after = std_of(pg, 'ATOM', s4c)
    ok = (close(num(a.get('st-out')), 35) and close(d1_after, 36) and close(d4_after, 7.5))
    REC.add(ACT, '4-4 S1寬放10→40', '過' if ok else '不過',
            'S1 標時 %s→%s(期望35);★對照:D1 %s→%s(必須 36 不動)、D4 %s→%s(必須 7.5 不動)'
            % (num(b.get('st-out')), num(a.get('st-out')), d1_before, d1_after,
               d4_before, d4_after),
            '' if ok else '系統錯',
            '規格 9-3 第 4 項;★這一項本身就帶對照組:證明寬放只作用在該道,不會外溢')
    open_seg(pg, mid, 'stitching')
    type_into(pg, pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % s), 'ap', 10)
    save(pg)
    REC.add(ACT, '4-4 還原', '過' if close(cell(pg, '主流', s, 'st-out'), 27.5) else '不過',
            '寬放改回 10 → 標時實得 %s(期望 27.5)' % cell(pg, '主流', s, 'st-out'), '', '')


def item5(pg, mid, REC):
    """post 印线 120→60 → 該組理論 4→2;裁斷合計 −2。"""
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D1')
    b_zone, b_seg = zone_sub(pg, '裁斷機'), seg_sum(pg)
    b_th = cell(pg, '裁斷機', s, 'po-post_marking')
    bd = pg.locator('table.zt[data-zone="裁斷機"] .pbadge[data-bk="post_marking"]')
    if bd.count():
        bd.first.click()
        pg.wait_for_timeout(250)
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    type_into(pg, r, 'ps-post_marking', 60)
    save(pg)
    a_th = cell(pg, '裁斷機', s, 'po-post_marking')
    a_zone, a_seg = zone_sub(pg, '裁斷機'), seg_sum(pg)
    d_zone = (num(a_zone['th']) or 0) - (num(b_zone['th']) or 0)
    d_seg = (num(a_seg['mp']) or 0) - (num(b_seg['mp']) or 0)
    ok = close(a_th, 2) and close(d_zone, -2, 0.002) and close(d_seg, -2, 0.002)
    REC.add(ACT, '4-5 post印线120→60', '過' if ok else '不過',
            '該組理論 %s→%s(期望 4→2);裁斷機小計理論 Δ%+.4f、裁斷頁籤 MP Δ%+.4f(期望皆 −2)'
            % (b_th, a_th, d_zone, d_seg), '' if ok else '系統錯',
            '規格 9-3 第 5 項;★徽章是**真點展開**再打字(規格 5-3),不是 evaluate 代按')
    if bd.count():
        pass
    type_into(pg, r, 'ps-post_marking', 120)
    save(pg)
    REC.add(ACT, '4-5 還原', '過' if close(cell(pg, '裁斷機', s, 'po-post_marking'), 4) else '不過',
            'post 標時改回 120 → 該組理論實得 %s(期望 4)'
            % cell(pg, '裁斷機', s, 'po-post_marking'), '', '')


def item6(pg, mid, REC):
    """改 D1 實際人數 → ★理論人數不動;段實際人數活加總跟著動。"""
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D1')
    b = read_row(pg, '裁斷機', s) or {}
    b_zone, b_seg = zone_sub(pg, '裁斷機'), seg_sum(pg)
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    type_into(pg, r, 'ac', 3)
    save(pg)
    m = read_row(pg, '裁斷機', s) or {}
    type_into(pg, r, 'ac', 9)
    save(pg)
    a = read_row(pg, '裁斷機', s) or {}
    a_zone, a_seg = zone_sub(pg, '裁斷機'), seg_sum(pg)
    th_fixed = close(num(a.get('th-out')), 1.2)
    d_ac = (num(a_zone['ac']) or 0) - (num(m.get('ac')) or 0)
    ok = th_fixed and close(d_ac, 6, 0.002)
    REC.add(ACT, '4-6 D1實際人數3→9', '過' if ok else '不過',
            '理論人數 %s→%s(★必須不動,EOLR120 版 1.2);分區實際人數 %s→%s(Δ%+.4f,期望+6);'
            '頁籤實際 %s→%s' % (num(b.get('th-out')), num(a.get('th-out')),
                                 b_zone['ac'], a_zone['ac'], d_ac, b_seg['ac'], a_seg['ac']),
            '' if ok else '系統錯',
            '規格 9-3 第 6 項(C-035 修正後表述「依當時所在版本」:120版 1.2 / 60版 0.6)')
    clear_cell(pg, r, 'ac')
    save(pg)
    got = cell(pg, '裁斷機', s, 'ac')
    REC.add(ACT, '4-6 還原', '過' if got in (None, 0) else '不過',
            '實際人數清空,讀回實得 %s(期望空)' % got, '',
            '★清空要真的按 Delete;第一輪只送空字串 → 值仍是 9,而那一列還記成「過」——'
            '假綠當場修掉')


def item7(pg, mid, REC):
    """刪 D2 → 裁斷機小計 −0.32;★無殘影。"""
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D2')
    b_zone = zone_sub(pg, '裁斷機')
    # ★入口實查(不是照規格猜):ie_model_edit.html L821-827 —— 每一列的第一格帶
    #   `<span class="rowact">` 內含 `.btn-ins` / `.btn-del`,`onclick="deleteRowAt(z,seq)"`;
    #   L1183-1197 `deleteRowAt()` 先跳 AtlasDialog.confirm 再打 DELETE /ie_row。
    #   ★編輯頁**沒有**右鍵選單(那是列表頁 ie_list.html 的東西)——
    #     第一輪拿右鍵去點 → TimeoutError → 差點記成「刪不掉」的假紅。
    ctx_menu = False
    try:
        r.click(button='right')
        pg.wait_for_selector('#ctx', state='visible', timeout=2500)
        ctx_menu = True
        pg.keyboard.press('Escape')
    except Exception:
        pass
    # ★★C-048（2026-08-15）:規格第六部已更正為**序號欄內的常駐「插」「×」鈕**。
    #   ★判準跟著規格改,不再拿舊規格判紅（鐵則⑤:假紅要修斷言、不修修復）。
    #   ★★F-015③「同一動作入口數 > 1 ＝ 缺陷」⇒ 新判準是**兩件事都要成立**:
    #     ①常駐 `button.btn-del` **在** ②編輯頁右鍵選單 **不在**（不得兩個入口並存）
    n_del = pg.locator('table.zt[data-zone="裁斷機"] button.btn-del').count()
    n_ins = pg.locator('table.zt[data-zone="裁斷機"] button.btn-ins').count()
    ok47a = (n_del > 0 and n_ins > 0 and not ctx_menu)
    REC.add(ACT, '4-7a 刪除入口形狀', '過' if ok47a else '不過',
            '規格 第六部(C-048 更正後)「插入道/刪除道 ＝ 序號欄內的常駐鈕;★不再走右鍵」vs 實得:'
            '常駐 btn-del %d 顆、btn-ins %d 顆、編輯頁右鍵選單存在＝%s'
            % (n_del, n_ins, ctx_menu),
            '' if ok47a else '系統錯',
            '★C-048 的原始紀錄翻到了:`03_功能需求FRS.md` L17 **A4「增刪道」**★驗收標準逐字'
            '「`btn-ins`「插」在**下方**插入;`btn-del`「×」刪該道;序號重排」;'
            '`SIM_A4_20260813.md` 2026-08-13 headed 補做並驗過 **過 15 / 不過 0**。'
            'ie_model_edit.html L815 的「★★03 部 A4」就是指這一條,**不是批次代號**。'
            '依 8-4② 二比一(FRS 驗收標準+程式碼 vs IE_UI_SPEC §四)→ **規格書更正**,不改碼。'
            '★判準含「右鍵選單不得存在」:留著 × 又補一個右鍵刪除,那才是 F-015③ 的違規。')

    deleted, how = False, '常駐 button.btn-del ＋ AtlasDialog 確認'
    try:
        pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"] button.btn-del' % s
                   ).first.click(timeout=4000)
        pg.wait_for_selector('#atlas-dlg', state='visible', timeout=4000)
        pg.locator('#atlas-dlg-ok').click()
        pg.wait_for_timeout(1200)
        deleted = True
    except Exception as ex:
        how += ' → 失敗 %s' % type(ex).__name__
    a_zone = zone_sub(pg, '裁斷機')
    left = pg.evaluate("""() => {
        const t=document.querySelector('table.zt[data-zone="裁斷機"]');
        return Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r=>!r.getAttribute('data-newrow'))
            .map(r=>Array.from(r.querySelectorAll('input,select')).map(i=>i.value).find(v=>v)); }""")
    ghost = E.qdb("SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND part_name='D2'",
                  (mid,))[0][0]
    d = (num(a_zone['th']) or 0) - (num(b_zone['th']) or 0)
    ok = deleted and close(d, -0.32, 0.002) and ghost == 0
    REC.add(ACT, '4-7b 刪D2', '過' if ok else '不過',
            '刪除入口:%s;分區小計理論 %s→%s(Δ%+.4f,期望 −0.32);畫面剩下的道 %s;'
            '★回頭查 DB:part_name=D2 殘留 %d 列' % (how, b_zone['th'], a_zone['th'], d,
                                                     left, ghost),
            '' if ok else '系統錯',
            '規格 9-3 第 7 項＋第六部「刪除道 ＝ 該列右鍵,不設常駐 ×」;'
            '★無殘影要驗到 DB,不是只看畫面沒了')
    return deleted


def item8(pg, mid, REC):
    """存檔 → 重開頁 → 每一格值零漂移。"""
    open_seg(pg, mid, 'cutting')
    before = pg.evaluate("""() => {
        const o={};
        document.querySelectorAll('table.zt[data-zone]').forEach(t=>{
            const z=t.getAttribute('data-zone'); o[z]={};
            t.querySelectorAll('tr[data-zone][data-seq]').forEach(r=>{
                if(r.getAttribute('data-newrow')) return;
                const c={}; r.querySelectorAll('input,select').forEach(i=>{c[i.className]=i.value;});
                o[z][r.getAttribute('data-seq')]=c; }); });
        return o; }""")
    save(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(1800)
    after = pg.evaluate("""() => {
        const o={};
        document.querySelectorAll('table.zt[data-zone]').forEach(t=>{
            const z=t.getAttribute('data-zone'); o[z]={};
            t.querySelectorAll('tr[data-zone][data-seq]').forEach(r=>{
                if(r.getAttribute('data-newrow')) return;
                const c={}; r.querySelectorAll('input,select').forEach(i=>{c[i.className]=i.value;});
                o[z][r.getAttribute('data-seq')]=c; }); });
        return o; }""")
    drift = []
    for z in before:
        for s in before[z]:
            for k, v in before[z][s].items():
                got = (after.get(z, {}).get(s, {}) or {}).get(k)
                if got != v:
                    drift.append('%s/%s/%s: %s → %s' % (z, s, k, v, got))
    REC.add(ACT, '4-8 存檔重開零漂移', '過' if not drift else '不過',
            '重開頁後逐格比對:漂移 %d 格 %s' % (len(drift), drift[:6]),
            '' if not drift else '系統錯',
            '規格 9-3 第 8 項;比對範圍＝裁斷頁籤全部分區的全部 input(含衍生欄與 post)')


def item9(pg, br, mid, mid2, REC):
    """改 GD-M1 任一格 → ★GD-M2 所有值完全不動（★先讓 M2 有值,空表比對是弱斷言）。"""
    n2, fp2_before = model_fp(mid2)
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D1')
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    type_into(pg, r, 'lay', 2)
    save(pg)
    n2b, fp2_after = model_fp(mid2)
    d1 = cell(pg, '裁斷機', s, 'st-out')
    type_into(pg, r, 'lay', 4)
    save(pg)
    ok = (fp2_after == fp2_before) and close(d1, 72)
    REC.add(ACT, '4-9 改M1不動M2', '過' if ok else '不過',
            'GD-M1 的 D1 層數改 2(標時實得 %s,證明真的改到了);GD-M2 指紋 %s→%s、列數 %d→%d'
            % (d1, fp2_before, fp2_after, n2, n2b), '' if ok else '系統錯',
            '規格 9-3 第 9 項;★指紋涵蓋 M2 的 eolr/段/區/序/名/標時/正常/寬放/層/片/刀/連刀/實際人數。'
            '★該斷言的非恆綠性由第一幕紅向②證明(同一種指紋比法在真的被動到時會翻紅)')


def item10(pg, mid, REC):
    """灰底欄真點真打 → 輸入被拒。"""
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, '裁斷機', 'D1')
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
    attrs = pg.evaluate("""(a) => {
        const t=document.querySelector('table.zt[data-zone="裁斷機"]');
        const tr=t.querySelector('tr[data-seq="'+a.s+'"]');
        const i=tr.querySelector(':is(input,select).st-out');
        return i? {value:i.value, disabled:i.disabled, readOnly:i.readOnly,
                   tabIndex:i.tabIndex, cls:i.className}:null; }""", {'s': s})
    before = attrs['value'] if attrs else None
    typed_err = ''
    try:
        r.locator(':is(input,select).st-out').first.click(timeout=3000)
        pg.keyboard.type('999', delay=15)
    except Exception as ex:
        typed_err = type(ex).__name__
    after = pg.evaluate("""(a) => {
        const t=document.querySelector('table.zt[data-zone="裁斷機"]');
        const tr=t.querySelector('tr[data-seq="'+a.s+'"]');
        const i=tr.querySelector(':is(input,select).st-out'); return i? i.value:null; }""", {'s': s})
    ok = (after == before)
    REC.add(ACT, '4-10 灰底欄真點真打', '過' if ok else '不過',
            '標時欄屬性實得 disabled=%s readOnly=%s tabIndex=%s;真點真打 999 後值 %s→%s'
            '%s' % (attrs and attrs['disabled'], attrs and attrs['readOnly'],
                    attrs and attrs['tabIndex'], before, after,
                    ('(點擊本身被瀏覽器擋:%s)' % typed_err) if typed_err else ''),
            '' if ok else '系統錯',
            '規格 5-7「衍生欄灰底鎖死,點擊不可輸入」;ie_model_edit.html L584-586 '
            '`readonly disabled tabindex="-1"` → ★鍵盤與滑鼠都進不去')


def item11(pg, mid, REC):
    """ATOM 標時欄 → ★黃底可填（填不進去 ＝ 缺陷復發）。"""
    open_seg(pg, mid, 'cutting')
    s = seq_of(pg, 'ATOM', 'D4')
    info = pg.evaluate("""(a) => {
        const t=document.querySelector('table.zt[data-zone="ATOM"]');
        const tr=t.querySelector('tr[data-seq="'+a.s+'"]');
        const i=tr.querySelector(':is(input,select).s-standard_time, :is(input,select).st-out');
        return i? {cls:i.className, disabled:i.disabled, readOnly:i.readOnly,
                   value:i.value}:null; }""", {'s': s})
    r = pg.locator('table.zt[data-zone="ATOM"] tr[data-seq="%s"]' % s)
    ok_type = type_into(pg, r, 's-standard_time', 8.8)
    save(pg)
    got = cell(pg, 'ATOM', s, 's-standard_time')
    type_into(pg, r, 's-standard_time', 7.5)
    save(pg)
    back = cell(pg, 'ATOM', s, 's-standard_time')
    ok = ok_type and close(got, 8.8) and close(back, 7.5)
    REC.add(ACT, '4-11 ATOM標時黃底可填', '過' if ok else '不過',
            'ATOM 標時欄實得 %s;真打 8.8 → 存檔讀回 %s;還原 7.5 → 讀回 %s'
            % (info, got, back), '' if ok else '系統錯',
            '規格 2-3 #8「★Jim 更新:手填,不套寬放」;★填不進去＝缺陷復發')


def run(br, mid, REC, mid2=None, mid3=None):
    c = br.new_context(viewport={'width': 1900, 'height': 1050})
    pg = c.new_page()
    E.login(pg, 'editor')
    try:
        item1(pg, mid, REC)
        item2(pg, mid, REC)
        item3(pg, mid, REC)
        item4(pg, mid, REC)
        item5(pg, mid, REC)
        item6(pg, mid, REC)
        # 第 9 項要先讓 GD-M2 有值 —— 空表比對是弱斷言
        if mid2:
            prep_m2(br, mid2, REC)
            item9(pg, br, mid, mid2, REC)
        item10(pg, mid, REC)
        item11(pg, mid, REC)
        item7(pg, mid, REC)          # ★刪 D2 放最後：它會改變後面各項的基線
        item8(pg, mid, REC)
        E.shot(pg, '4_第四幕_裁斷頁籤聯動後')
    finally:
        c.close()


def prep_m2(br, mid2, REC):
    """★第 9 項的前置：GD-M2 要先有值，否則「M2 不動」在空表上恆綠。
    ①manager 真畫面把 GD-M2 分派給 editor（黃金零節:GD-SHOE-1 分派給 editor,GD-M2 在它底下）
    ②editor 真畫面在裁斷機建一道 E2:層1 片1 刀400 連刀1 → 標時 9（黃金八節 GD-M2 E2 標時 9）"""
    import sim7_act1 as A1
    cm = br.new_context(viewport={'width': 1680, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pm.wait_for_timeout(1000)
    A1.ctx_on(pm, pm.locator('tr.mrow[data-key="GD-M2"]').first, 'ctx-assign')
    A1.dlg_prompt(pm, E.USERS['editor'])
    cm.close()
    c = br.new_context(viewport={'width': 1900, 'height': 1050})
    pg = c.new_page()
    E.login(pg, 'editor')
    open_seg(pg, mid2, 'cutting')
    row = pg.locator('table.zt[data-zone="裁斷機"] tbody tr[data-newrow="1"]').last
    for cls, v in (('part', 'E2'), ('lay', 1), ('qty', 1), ('cph', 400), ('il', 1), ('ap', 10)):
        type_into(pg, row, cls, v)
    save(pg)
    n, fp = model_fp(mid2)
    s = seq_of(pg, '裁斷機', 'E2')
    st = cell(pg, '裁斷機', s, 'st-out') if s else None
    E.shot(pg, '4-9前置_GD-M2建E2')
    c.close()
    REC.add(ACT, '4-9 前置·GD-M2 建一道', '過' if (n and close(st, 9)) else '不過',
            'GD-M2 分派給 editor 後真畫面建 E2(層1 片1 刀400 連刀1)→ 標時實得 %s(期望 9);'
            'GD-M2 IE 列數 %d、指紋 %s' % (st, n, fp), '' if n else '系統錯',
            '★黃金八節「GD-M2 E2 cutting 標時 9」;先讓 M2 非空,第 9 項才不是空表恆綠')
