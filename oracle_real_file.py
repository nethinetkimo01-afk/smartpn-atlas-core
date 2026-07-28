#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
oracle_real_file.py — 從 **Jim 的原始進度表** 讀出側算基準（獨立 oracle）

★ 這支存在的唯一理由（TEST_DOCTRINE 問一）：
  側算基準**必須獨立於被測系統**。拿系統自己回的欄位互相加減，那叫內部一致性，
  不叫驗算——系統前提錯了它照樣自洽、照樣全綠。
  所以期望值一律從**Jim 的原始 xlsx** 重新算，這支就是那個來源。

★ 本檔**不含任何真值**（料號／鞋名／訂單號一律不寫進 repo，入規27）。
  真值一律**執行時從真檔讀**。

路徑（D-38：絕不寫死桌面路徑，換機必壞）：
    set ATLAS_JIM_XLSX=<6月正式進度表的完整路徑>
    未設 → fail-loud 指名，不猜、不用預設檔頂替。

用法：
    python oracle_real_file.py            :: 印出讀到的基準（自檢用，不印真值）
    from oracle_real_file import load_schedule_oracle
"""
import os
import sys

ENV_KEY = 'ATLAS_JIM_XLSX'
SHEET = '說明表'

# 說明表的欄位位置（1-based；2026-07-28 實讀 6 月檔確認）
# 左區塊（排程側）／右區塊（訂單側）；r2 是表頭，資料自 r3 起。
COL = {
    'month': 2, 'day': 3, 'total_out': 4, 'rate_left': 5,
    'work_hours': 6, 'sched_cum': 7,
    'order_no': 10, 'art': 11, 'qty': 12, 'rate_right': 13, 'done_hours': 14,
}
HEADER_ROW = 2
FIRST_DATA_ROW = 3


class OracleUnavailable(Exception):
    """fail-loud：講清楚缺什麼，不靜默回空值（空值會讓下游測試假綠）。"""


def _resolve_path(path=None):
    p = path or os.environ.get(ENV_KEY)
    if not p:
        raise OracleUnavailable(
            '未設 %s → 不知道 Jim 的原始進度表在哪。\n'
            '  這支是側算基準的來源，**沒有它就不能宣稱驗算過**（不猜、不用預設檔頂替）。\n'
            '  設法：set %s=<6月正式進度表.xlsx 的完整路徑>' % (ENV_KEY, ENV_KEY))
    if not os.path.isfile(p):
        raise OracleUnavailable('%s 指向的檔案不存在：%s' % (ENV_KEY, p))
    return p


def load_schedule_oracle(path=None):
    """回傳側算基準。**全部從真檔重算，不引用系統任何數字。**

    回傳 dict：
      hourly_rate      小時排量（全表一致時給該值；不一致則給 None 並在 anomalies 指名）
      work_hours       [每列工作時數]（實得非固定，有多種值）
      sched_cum        [排程累積工作時數]（真檔原值）
      sched_cum_calc   [工作時數逐列累加]（**我自己重算的**，用來對真檔原值）
      orders           [{'qty':…, 'rate':…, 'done_hours':…}]（不含料號/訂單號）
      done_expect      [qty / hourly_rate]（**我自己重算的**期望完成時數）
      rows             資料列數
      anomalies        據實列出的異常（空 list 代表沒有）
    """
    p = _resolve_path(path)
    try:
        import openpyxl
    except ImportError as e:
        raise OracleUnavailable('缺 openpyxl，讀不了真檔：%s' % e)

    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    try:
        if SHEET not in wb.sheetnames:
            # ★實得：8 月檔**沒有**說明表 → 不可假設分頁必存在
            raise OracleUnavailable(
                '這份檔沒有「%s」分頁（實得：8 月檔就沒有）。分頁清單共 %d 個。\n'
                '  → 側算基準取不到，**不得改用系統自己的數字頂替**。'
                % (SHEET, len(wb.sheetnames)))
        ws = wb[SHEET]
        rows = list(ws.iter_rows(min_row=FIRST_DATA_ROW, max_row=ws.max_row,
                                 values_only=True))
    finally:
        wb.close()

    def cell(r, key):
        i = COL[key] - 1
        return r[i] if i < len(r) else None

    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    anomalies = []
    work_hours, sched_cum, orders, rates = [], [], [], []

    for r in rows:
        wh = num(cell(r, 'work_hours'))
        sc = num(cell(r, 'sched_cum'))
        if wh is not None:
            work_hours.append(wh)
        if sc is not None:
            sched_cum.append(sc)
        for k in ('rate_left', 'rate_right'):
            v = num(cell(r, k))
            if v is not None:
                rates.append(v)
        q, dh = num(cell(r, 'qty')), num(cell(r, 'done_hours'))
        if q is not None:
            orders.append({'qty': q, 'rate': num(cell(r, 'rate_right')),
                           'done_hours': dh})

    uniq = sorted(set(rates))
    if len(uniq) == 1:
        hourly = uniq[0]
    else:
        hourly = None
        anomalies.append('小時排量**不是全表一致**，出現 %d 種值 → 不給單一基準，'
                         '由呼叫端逐列取用（不挑一個當代表，那會靜默用錯）' % len(uniq))

    # ★ 我自己重算的期望值（不是抄真檔那一欄）——這樣才對得起「獨立」兩個字
    done_expect = []
    for o in orders:
        rate = o['rate'] if o['rate'] else hourly
        done_expect.append(o['qty'] / rate if rate else None)

    cum, sched_cum_calc = 0.0, []
    for r in rows:
        wh = num(cell(r, 'work_hours'))
        if wh is not None:
            cum += wh
        sched_cum_calc.append(cum)

    return {
        'source': p,
        'hourly_rate': hourly,
        'hourly_rate_values': uniq,
        'work_hours': work_hours,
        'work_hours_distinct': sorted(set(work_hours)),
        'sched_cum': sched_cum,
        'sched_cum_calc': sched_cum_calc,
        'orders': orders,
        'done_expect': done_expect,
        'rows': len(rows),
        'anomalies': anomalies,
    }


if __name__ == '__main__':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    try:
        o = load_schedule_oracle()
    except OracleUnavailable as e:
        print('[X] oracle 不可用（fail-loud，不靜默）：\n%s' % e)
        sys.exit(2)
    print('來源檔：%s' % o['source'])
    print('資料列數        ：%d' % o['rows'])
    print('小時排量        ：%s（出現過的值：%s）' % (o['hourly_rate'], o['hourly_rate_values']))
    print('工作時數（相異）：%s　← 實得非固定，任何寫死都是缺陷' % o['work_hours_distinct'])
    print('訂單列數        ：%d' % len(o['orders']))
    print('異常            ：%s' % (o['anomalies'] or '無'))
    print('★ 本輸出**不含**任何料號／鞋名／訂單號（入規27）')
