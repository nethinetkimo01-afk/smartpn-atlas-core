# -*- coding: utf-8 -*-
"""由 1_規格\\00_索引.md 產生 1_規格\\00_索引_一頁.md(工單_20261017_制度合併與資料中心整理 第七項 1)。
格式:條號 / 哪個檔 / 一行摘要。條號 = 索引裡的「節-小節-序號」(例 1-A-03);摘要 = 主題 · 現在是否有效。
索引更新就重產;preflight 第 7 項會用 --stdout 重產並逐字比對。
★條號不得位移(2026-10-19 實得:索引第 1 節中間多插一列,1-12 從 129部署基準 變成 129現場驗收單,中樞 002 / 003 的引用全跟著錯):
  條號 → 檔 記在 3_過程\\00_索引_條號基準.json。重產時,某個既有條號改指別的檔、而原本那個檔還在索引裡(只是換了條號)
  = 位移 → 拒寫、exit 2;新列一律接在該節最後(新條號)。原本那個檔已不在索引裡(改名歸檔)→ 允許,基準跟著更新。
用法:python tools/index_onepage.py [--dc D:\\smartpn-datacenter\\DC] [--stdout]
"""
import json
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


BASE = '00_索引_條號基準.json'


def mapping(onepage_text):
    m = {}
    for ln in onepage_text.split('\n'):
        c = [x.strip() for x in ln.strip().strip('|').split('|')]
        if len(c) >= 2 and re.match(r'^\d+-(?:[A-Z]-)?\d{2}$', c[0]):
            m[c[0]] = c[1]
    return m


def shifts(base, new):
    """回傳 [(條號, 原檔, 現檔)]:既有條號改指別的檔,而原檔仍在新索引裡(= 被擠到別的條號)。"""
    files_now = set(new.values())
    return [(k, v, new.get(k)) for k, v in sorted(base.items()) if new.get(k) != v and v in files_now]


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
    bp = os.path.join(a.dc, '3_過程', BASE)
    new = mapping(out)
    base = json.load(open(bp, encoding='utf-8')) if os.path.exists(bp) else {}
    bad = shifts(base, new)
    if bad:
        print('拒寫:索引條號位移 %d 個(新列要接在該節最後,不得插在中間):' % len(bad))
        for k, v, w in bad[:10]:
            print('  %s 原指 %s,現在指 %s' % (k, v, w))
        sys.exit(2)
    dst = os.path.join(a.dc, '1_規格', '00_索引_一頁.md')
    with open(dst, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    os.makedirs(os.path.dirname(bp), exist_ok=True)
    with open(bp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(new, f, ensure_ascii=False, indent=0)
    print('寫出 %s(%d 列);條號基準 %d 個' % (dst, out.count('\n| ') - 1, len(new)))


if __name__ == '__main__':
    main()
