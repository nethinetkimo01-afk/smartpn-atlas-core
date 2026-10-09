# -*- coding: utf-8 -*-
r"""S1 · ★「所用工具/機器名稱」兩層下拉 —— ★真畫面驗證(Jim 2026-08-18)。

★要證明的四件(★工單逐字):
   ① ★點得開       ② ★選得到       ③ ★存得進去
   ④ ★三段清單★各自不同(★附選項數與截圖)

★★第一層 = segment(Stitching 20 / Assembly 29 / Stockfitting 14,合計 63)
★★第二層 = 該段機器,★顯示「越文 + 中文」,★序號是分頁內流水號
★出處:Jim 上傳的《Những_công_cụ_sử_dụng_所用工具.xlsx》—— ★三分頁,★不是一張通用清單。
★全程真畫面(D1):真點擊、`keyboard.type` 逐字元;★evaluate 只用來【讀】。
"""
import sys

import sim7_act2 as A2
import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ie 段 → 該段第一個有「所用工具/機器名稱」欄的分區(★由 Excel 規格決定,不寫死)
SEG_ZONE = {'stitching': '針車主流', 'assembly': '成型主流', 'stf': '打粗'}
EXPECT_N = {'stitching': 20, 'assembly': 29, 'stf': 14}


def read_datalist(pg):
    """★讀畫面上機種那一格的選項(★只讀不寫)。

    ★★C-741(2026-08-21,E8/G-32):★那一格★已經是真的 `<select>` ——
      ★`<datalist id="mtlist">` ★不再輸出(★沒有人用的那一份清單必然先過期,D-42)。
    ★∴ 清單改從【那一格自己的 `<option>`】讀 —— ★那才是使用者真的看得到的清單;
      ★★空值那一個 option ★不算一個機種(★不扣掉的話 20/29/14 會各多一個,
      ★而那是一個【看起來很像對的錯】)。
    ★退路留著:★真的退回 `<input list=mtlist>` 時這一支仍讀得到。
    """
    return pg.evaluate("""() => {
        const inp = document.querySelector('table.zt :is(input,select).s-machine_type,'
                                         + ' table.zt :is(input,select).s-equipment_type');
        const d = (inp && inp.tagName === 'SELECT') ? inp
                : document.getElementById('mtlist');
        if (!d) return null;
        return Array.from(d.querySelectorAll('option'))
                    .filter(o => o.value !== '')
                    .map(o => ({value: o.value,
                                label: o.getAttribute('label') || o.textContent || ''}));
    }""")


def run(pg, mid, REC, ACT='S1-下拉'):
    seen = {}
    for seg, zone in SEG_ZONE.items():
        A2.open_seg(pg, mid, seg, 120)
        opts = read_datalist(pg)
        n = len(opts or [])
        seen[seg] = [o['value'] for o in (opts or [])]
        # ① 點得開:datalist 存在且選項數 = 該段應有數
        ok1 = (opts is not None) and n == EXPECT_N[seg]
        REC.add(ACT, '%s ①點得開(下拉存在+選項數)' % seg, '過' if ok1 else '不過',
                '★那一格自己的 <option> 數 = %d(★期望 %d);★前三筆 label = %s'
                % (n, EXPECT_N[seg], [o['label'] for o in (opts or [])[:3]]),
                '' if ok1 else '下拉不存在或選項數不符', '真畫面 讀那一格自己的 <option>')
        # ★label 要是「序號. 越文 中文」
        lab = (opts or [{}])[0].get('label', '')
        ok_lab = bool(lab) and lab[0].isdigit() and '. ' in lab
        REC.add(ACT, '%s label = 序號.越文+中文' % seg, '過' if ok_lab else '不過',
                '★第 1 筆 label 實得「%s」(★Jim 的檔格式:序號 + 越文 + 中文)' % lab,
                '' if ok_lab else 'label 格式不符', '真畫面')
        if not opts:
            continue
        # ② 選得到 + ③ 存得進去:★真點真打該段清單裡的某一個值
        pick = opts[min(2, n - 1)]['value']
        row = A2.new_row(pg, zone)
        A2.type_into(pg, row, 'pn', '下拉驗證道')
        typed = A2.type_into(pg, row, A2.src_cls('machine_type'), pick)
        msg = A2.save(pg)
        got = E.qdb("SELECT machine_type FROM model_ie_process WHERE model_id=? "
                    "AND segment=? AND zone=? AND machine_type IS NOT NULL "
                    "ORDER BY id DESC LIMIT 1", (mid, seg, zone))
        stored = got[0][0] if got else None
        ok23 = typed and stored == pick
        REC.add(ACT, '%s ②選得到③存得進去' % seg, '過' if ok23 else '不過',
                '★真打進「%s」= %s;存檔訊息「%s」;★回頭查 DB 實得「%s」(★期望「%s」)'
                % (pick, typed, msg, stored, pick),
                '' if ok23 else '選不到或存不進去', '真畫面 + 回頭查 DB')
        E.shot(pg, 'S1_下拉_%s_%d選項' % (seg, n))
    # ④ 三段清單各自不同
    pairs, same = [], 0
    segs = list(SEG_ZONE)
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b = segs[i], segs[j]
            eq = set(seen.get(a, [])) == set(seen.get(b, []))
            same += 1 if eq else 0
            pairs.append('%s(%d) vs %s(%d) 相同=%s 交集=%d'
                         % (a, len(seen.get(a, [])), b, len(seen.get(b, [])), eq,
                            len(set(seen.get(a, [])) & set(seen.get(b, [])))))
    REC.add(ACT, '④三段清單各自不同', '過' if same == 0 else '不過',
            '；'.join(pairs) + ';★完全相同的配對數 = %d(★期望 0)' % same,
            '' if same == 0 else '三段清單相同 ⇒ 沒有依段過濾', '真畫面 逐段讀那一格自己的 <option>')
    return seen
