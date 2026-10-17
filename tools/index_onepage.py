# -*- coding: utf-8 -*-
"""由 1_規格\\00_索引.md 產生 1_規格\\00_索引_一頁.md(工單_20261017_制度合併與資料中心整理 第七項 1)。
格式:條號 / 哪個檔 / 一行摘要。條號 = 索引裡的「節-小節-序號」(例 1-A-03);摘要 = 主題 · 現在是否有效。
索引更新就重產;preflight 第 7 項會用 --stdout 重產並逐字比對。
用法:python tools/index_onepage.py [--dc D:\\smartpn-datacenter\\DC] [--stdout]
"""
import argparse
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def build(text):
    sec, sub, n = '', '', 0
    rows = []
    for ln in text.split('\n'):
        m = re.match(r'^##\s+([一二三四五六七八九十]+)、', ln)
        if m:
            sec = '一二三四五六七八九十'.index(m.group(1)[0]) + 1
            sub, n = '', 0
            continue
        m = re.match(r'^###\s+\d+-([A-Z])', ln)
        if m:
            sub, n = m.group(1), 0
            continue
        if not ln.startswith('|') or re.match(r'^\|\s*(-|檔名|#|編號)', ln):
            continue
        c = [x.strip() for x in ln.strip().strip('|').split('|')]
        if len(c) < 2 or re.match(r'^C\d+$', c[0]):     # 矛盾清單的列不是檔,一頁版只列檔
            continue
        n += 1
        num = '%s-%s-%02d' % (sec, sub, n) if sub else '%s-%02d' % (sec, n)
        summary = c[1] + ((' · ' + c[-1]) if len(c) >= 3 else '')
        rows.append('| %s | %s | %s |' % (num, c[0].replace('|', '｜'), summary.replace('|', '｜')))
    head = ['# 規格索引 · 一頁', '',
            '> 由 `1_規格\\00_索引.md` 機械產生(`tools\\index_onepage.py`),不手改;索引更新就重產。', '',
            '| 條號 | 哪個檔 | 一行摘要 |', '|---|---|---|']
    return '\n'.join(head + rows) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dc', default=r'D:\smartpn-datacenter\DC')
    ap.add_argument('--stdout', action='store_true')
    a = ap.parse_args()
    src = os.path.join(a.dc, '1_規格', '00_索引.md')
    with open(src, encoding='utf-8') as f:
        out = build(f.read())
    if a.stdout:
        sys.stdout.write(out)
        return
    dst = os.path.join(a.dc, '1_規格', '00_索引_一頁.md')
    with open(dst, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    print('寫出 %s(%d 列)' % (dst, out.count('\n| ') - 1))


if __name__ == '__main__':
    main()
