# -*- coding: utf-8 -*-
"""中樞開場「已讀行」檢查(工單_20261017_制度合併與資料中心整理 第七項 4;規定在 00_中樞必讀.md 第二節)。
每個新視窗第一則回覆開頭必印「已讀:中樞必讀 日期 / 索引 日期」;缺這一行＝未查即答。
本工具檢查一則回覆的第一行:格式對、兩個日期 = 兩個檔實際的最後修改日(印舊日期 = 沒讀到最新版)。
用法:python tools/check_readline.py <回覆文字檔> [--dc 路徑];不合 → exit 1。
"""
import argparse
import datetime
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PAT = re.compile(r'^已讀[::]\s*中樞必讀\s+(\d{4}-\d{2}-\d{2})\s*/\s*索引\s+(\d{4}-\d{2}-\d{2})\s*$')


def check(first_line, dc):
    m = PAT.match(first_line.strip())
    if not m:
        return False, '第一行不是「已讀:中樞必讀 日期 / 索引 日期」 → 未查即答'
    want = [datetime.date.fromtimestamp(os.path.getmtime(os.path.join(dc, p))).isoformat()
            for p in ('00_中樞必讀.md', os.path.join('1_規格', '00_索引.md'))]
    got = [m.group(1), m.group(2)]
    if got != want:
        return False, '日期對不上:印 %s,實際 %s' % (got, want)
    return True, ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('reply')
    ap.add_argument('--dc', default=r'D:\smartpn-datacenter\DC')
    a = ap.parse_args()
    with open(a.reply, encoding='utf-8') as f:
        first = f.readline()
    ok, why = check(first, a.dc)
    print('已讀行:' + ('過' if ok else '不過(%s)' % why))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
