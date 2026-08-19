# -*- coding: utf-8 -*-
r"""★J① 之一 · ★先改規格書(★A2:先改 Excel → 再改系統)——【備註】這一欄整欄移除。

★出處:Jim 2026-08-19 `_INBOX` 第二版 ①「★掃 DOM 文字節點…『備註』…命中數必須 = 0」
       + 「★Excel 的備註列一併移除」。

★★做法沿用 **C-516** 踩過的那條:★**清內容,不刪列/不刪欄** ——
  `openpyxl` 的 `delete_rows()/delete_cols()` ★不會跟著調整公式參照,
  ★而理論人數公式全部指向 `$B$4`,★刪一欄會讓整頁指到別的格★而畫面看起來完全正常。

★本腳本動兩種格,★其餘一格不碰:
  ① IE 表本體(針車 / 成型 / STF)的欄名列上那 **10** 格「備註」
  ② `⑪欄位明細` 裡【★定義這一欄】的那 **9** 列(欄序 12 / 欄位名 = 備註)★整列清空
★★★不碰 `⑪欄位明細` 的 **H 欄**(它自己那一欄就叫「備註」,★是規格書寫給開發看的
   註記欄,★與【員工畫面】無關;★清掉它等於把規格書 180 格註記毀掉)——
   ★這是中樞的判斷,★據實記在 C-677,★不是漏掉。
"""
import shutil
import sys

import openpyxl

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
XLSX = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'
BAK = r'D:\smartpn-datacenter\DC\4_參考\M1_IE_素材\IE規格書_Jim版_備份_移除備註欄前_20260819.xlsx'
IE_SHEETS = ('裁斷', '針車', '成型', 'STF')


def survey(wb):
    """★不變式:分區數 / 欄名總格數 / 公式格數 —— ★改完要能逐項對得上。"""
    zones = cols = formulas = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str):
                    if v.startswith('■ 分區'):
                        zones += 1
                    if v.startswith('='):
                        formulas += 1
    for name in IE_SHEETS:
        ws = wb[name]
        for row in ws.iter_rows():
            for c in row:
                if c.value == '序號':          # 欄名列的第一格
                    r = c.row
                    cols += sum(1 for i in range(1, ws.max_column + 1)
                                if ws.cell(r, i).value not in (None, ''))
    return {'分區': zones, 'IE表欄名總數': cols, '公式格': formulas}


def main():
    wb = openpyxl.load_workbook(XLSX, data_only=False)
    before = survey(wb)
    print('★改前:%s' % before)

    changed = []
    # ① IE 表本體的欄名「備註」
    for name in IE_SHEETS:
        ws = wb[name]
        for row in ws.iter_rows():
            for c in row:
                if c.value == '備註':
                    changed.append('%s!%s 欄名「備註」→ (空)' % (name, c.coordinate))
                    c.value = None
    # ② ⑪欄位明細 裡【定義這一欄】的列(D 欄 = 備註)整列清空
    ws = wb['⑪欄位明細']
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 4).value == '備註':
            vals = [ws.cell(r, i).value for i in range(1, ws.max_column + 1)]
            changed.append('⑪欄位明細!第%d列 整列清空 %s'
                           % (r, [str(v)[:12] for v in vals if v not in (None, '')]))
            for i in range(1, ws.max_column + 1):
                ws.cell(r, i).value = None

    print('★動了 %d 處:' % len(changed))
    for x in changed:
        print('   ' + x)

    after = survey(wb)
    print('★改後:%s' % after)
    ok = (after['分區'] == before['分區'] and after['公式格'] == before['公式格']
          and after['IE表欄名總數'] == before['IE表欄名總數'] - 10)
    print('★不變式:分區 %d→%d(要一樣)、公式格 %d→%d(要一樣)、IE 表欄名 %d→%d(要少 10)⇒ %s'
          % (before['分區'], after['分區'], before['公式格'], after['公式格'],
             before['IE表欄名總數'], after['IE表欄名總數'], '過' if ok else '★不過'))
    if not ok:
        print('★★不變式不過 ⇒ ★不存檔(★不留半套)')
        return 1
    if '--write' not in sys.argv:
        print('★(乾跑;要真的寫檔請加 --write)')
        return 0
    shutil.copy2(XLSX, BAK)
    wb.save(XLSX)
    print('★已備份 → %s' % BAK)
    print('★已存檔 → %s' % XLSX)
    return 0


if __name__ == '__main__':
    sys.exit(main())
