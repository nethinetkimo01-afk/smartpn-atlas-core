# -*- coding: utf-8 -*-
r"""★本檔【機械產生】—— ★不得手改。

★來源     DC\M1_IE\IE規格書_Jim版.xlsx 的 裁斷 / 針車 / 成型 / STF 四分頁
★產生器   scratchpad\gen_excel_spec.py(★同輪隨 SESSION 檔留路徑)
★依據     BT-17(Excel = 規格書本體)/ BT-18(系統與它不一致 → 改系統)
★★為什麼生成而不手寫:手打 225 個欄名 = 225 次打錯的機會,
   ★而且打錯了看起來完全正常。生成表可從 Excel 重算 ⇒ Excel 改了重跑就對上。
★★只含【結構】,★不含任何儲存格值 —— SUM 分頁(含真鞋型/真料號)★連讀都沒讀。
"""

# (segment, zone) -> [(Excel 欄名, 系統 key, 性質, Excel 公式), ...]
# ★★欄序 = ★list 的順序,★逐字照 Excel,★不得重排。
EXCEL_ZONE_COLS = {
    ('cutting', '裁斷機'): [
        ('序號', 'seq', '手填', None),
        ('材料', 'mat_cat', '手填', None),
        ('部件', 'part_name', '手填', None),
        ('層數', 'layers_per_cut', '手填', None),
        ('片數/雙', 'qty_per_pair', '手填', None),
        ('標準刀數/H', 'cut_per_hour', '手填', None),
        ('連刀', 'interlock_cut', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '公式', '=(3600/F11/D11/G11)*E11'),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=I11*((1+(H11/100)))'),
        ('理論人數', 'theory_operators', '公式', '=J11/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('印线/画线_標準時間', 'post::印线/画线::std', '手填', None),
        ('印线/画线_理論人數', 'post::印线/画线::theory', '公式', '=M11/$B$4'),
        ('印线/画线_實際人數', 'post::印线/画线::actual', '手填', None),
        ('削皮_標準時間', 'post::削皮::std', '手填', None),
        ('削皮_理論人數', 'post::削皮::theory', '公式', '=P11/$B$4'),
        ('削皮_實際人數', 'post::削皮::actual', '手填', None),
        ('贴补强_標準時間', 'post::贴补强::std', '手填', None),
        ('贴补强_理論人數', 'post::贴补强::theory', '公式', '=IF(N(S11)=0,"—",S11/$B$4)'),
        ('贴补强_實際人數', 'post::贴补强::actual', '手填', None),
        ('涂边_標準時間', 'post::涂边::std', '手填', None),
        ('涂边_理論人數', 'post::涂边::theory', '公式', '=IF(N(V11)=0,"—",V11/$B$4)'),
        ('涂边_實際人數', 'post::涂边::actual', '手填', None),
        ('热压_標準時間', 'post::热压::std', '手填', None),
        ('热压_理論人數', 'post::热压::theory', '公式', '=IF(N(Y11)=0,"—",Y11/$B$4)'),
        ('热压_實際人數', 'post::热压::actual', '手填', None),
        ('打磨_標準時間', 'post::打磨::std', '手填', None),
        ('打磨_理論人數', 'post::打磨::theory', '公式', '=IF(N(AB11)=0,"—",AB11/$B$4)'),
        ('打磨_實際人數', 'post::打磨::actual', '手填', None),
    ],
    ('cutting', '裁斷手工'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C20*((1+(D20/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E20/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', 'ATOM'): [
        ('序號', 'seq', '手填', None),
        ('部件', 'part_name', '手填', None),
        ('層數', 'layers_per_cut', '手填', None),
        ('機器速度', 'machine_speed', '手填', None),
        ('片數/雙', 'qty_per_pair', '手填', None),
        ('機器切割時間', 'machine_cut_time', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '公式', '=F28/C28*E28'),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=G28*((1+(H28/100)))'),
        ('理論人數', 'theory_operators', '公式', '=I28/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', 'EMMA'): [
        ('序號', 'seq', '手填', None),
        ('部件', 'part_name', '手填', None),
        ('層數', 'layers_per_cut', '手填', None),
        ('機器速度', 'machine_speed', '手填', None),
        ('片數/雙', 'qty_per_pair', '手填', None),
        ('機器切割時間', 'machine_cut_time', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '公式', '=F36/C36*E36'),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=G36*((1+(H36/100)))'),
        ('理論人數', 'theory_operators', '公式', '=I36/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', 'Laser'): [
        ('序號', 'seq', '手填', None),
        ('部件', 'part_name', '手填', None),
        ('層數', 'layers_per_cut', '手填', None),
        ('機器速度', 'machine_speed', '手填', None),
        ('片數/雙', 'qty_per_pair', '手填', None),
        ('機器切割時間', 'machine_cut_time', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '公式', '=F44/C44*E44'),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=G44*((1+(H44/100)))'),
        ('理論人數', 'theory_operators', '公式', '=I44/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', 'YINGHUI'): [
        ('序號', 'seq', '手填', None),
        ('部件', 'part_name', '手填', None),
        ('層數', 'layers_per_cut', '手填', None),
        ('機器速度', 'machine_speed', '手填', None),
        ('片數/雙', 'qty_per_pair', '手填', None),
        ('機器切割時間', 'machine_cut_time', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '公式', '=F52/C52*E52'),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=G52*((1+(H52/100)))'),
        ('理論人數', 'theory_operators', '公式', '=I52/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', '移印'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C60*((1+(D60/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E60/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', '轉印'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C68*((1+(D68/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E68/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('cutting', '其它直工'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('stitching', '針車主流'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C11*((1+(D11/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E11/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stitching', '針車支流'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C18*((1+(D18/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E18/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stitching', '折边'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C25*((1+(D25/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E25/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stitching', '電腦針車'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('換線芯時間(秒/雙)', 'bobbin_change_time', '手填', None),
        ('手工时间', 'manual_time', '手填', None),
        ('换夹板', 'clamp_change_time', '手填', None),
        ('机器时间', 'machine_time', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '公式', '=IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,(C33+D33+E33)-F33)'),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=G32*((1+(H32/100)))'),
        ('理論人數', 'theory_operators', '公式', '=I32/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
    ],
    ('stitching', '其它直工'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('assembly', '成型主流'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C11*((1+(D11/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E11/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('assembly', '成型支流'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=C18*((1+(D18/100)))'),
        ('理論人數', 'theory_operators', '公式', '=E18/$B$4'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('assembly', '成型UV'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('EOLR', 'row_eolr', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=D25*((1+(E25/100)))'),
        ('理論人數', 'theory_operators', '公式', '=F25/(3600/C25)'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('assembly', '其它直工'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('實際人數', 'actual_operators', '手填', None),
    ],
    ('stf', '打粗'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('EOLR', 'row_eolr', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=D10*((1+(E10/100)))'),
        ('理論人數', 'theory_operators', '公式', '=F10/(3600/C10)'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stf', '水洗'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('EOLR', 'row_eolr', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=D17*((1+(E17/100)))'),
        ('理論人數', 'theory_operators', '公式', '=F17/(3600/C17)'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stf', '照射'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('EOLR', 'row_eolr', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=D24*((1+(E24/100)))'),
        ('理論人數', 'theory_operators', '公式', '=F24/(3600/C24)'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stf', '貼底'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('EOLR', 'row_eolr', '手填', None),
        ('正常時間 (秒/雙)', 'normal_time', '手填', None),
        ('寬放率%', 'allowance_pct', '手填', None),
        ('標準時間(秒/雙)', 'standard_time', '公式', '=D30*((1+(E30/100)))'),
        ('理論人數', 'theory_operators', '公式', '=F30/(3600/C30)'),
        ('實際人數', 'actual_operators', '手填', None),
        ('所用工具/機器名稱', 'machine_type', '手填', None),
        ('機器數量', 'machine_qty', '手填', None),
        ('備註', 'note', '手填', None),
    ],
    ('stf', '其它直工'): [
        ('序號', 'seq', '手填', None),
        ('流程', 'process_name', '手填', None),
        ('實際人數', 'actual_operators', '手填', None),
    ],
}

# segment -> Excel 上分區出現的順序(★頁籤內的排序道就是這個順序)
EXCEL_ZONE_ORDER = {'cutting': ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工'], 'stitching': ['針車主流', '針車支流', '折边', '電腦針車', '其它直工'], 'assembly': ['成型主流', '成型支流', '成型UV', '其它直工'], 'stf': ['打粗', '水洗', '照射', '貼底', '其它直工']}

# segment -> 頁首 EOLR / TT 的實得(★TT = 3600/EOLR,BT-20)
EXCEL_PAGE_HEAD = {'cutting': {'eolr_row': 3, 'eolr_default': 120, 'tt_row': 4, 'tt_formula': '=3600/B3'}, 'stitching': {'eolr_row': 3, 'eolr_default': 120, 'tt_row': 4, 'tt_formula': '=3600/B3'}, 'assembly': {'eolr_row': 3, 'eolr_default': 60, 'tt_row': 4, 'tt_formula': '=3600/B3'}, 'stf': {'eolr_row': 3, 'eolr_default': 190, 'tt_row': None, 'tt_formula': None}}


def excel_cols(segment, zone):
    """該分區 Excel 上的欄清單(★系統 key,★含 post:: 虛擬 key)。"""
    return [c[1] for c in EXCEL_ZONE_COLS.get((segment, zone), ())]


def excel_col_label(segment, zone, key):
    """★Jim 在 Excel 上打的那個字(★使用者看到什麼就顯示什麼,C-277)。"""
    for nm, k, _n, _f in EXCEL_ZONE_COLS.get((segment, zone), ()):
        if k == key:
            return nm
    return None


def excel_col_nature(segment, zone, key):
    """★手填 / 公式 —— ★性質也是規格的一部分(S5 四維度之一)。"""
    for _nm, k, n, _f in EXCEL_ZONE_COLS.get((segment, zone), ()):
        if k == key:
            return n
    return None

