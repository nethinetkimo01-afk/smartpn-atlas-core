# -*- coding: utf-8 -*-
"""每天開工先對整個 DC 做快照(檔名 / 大小 / 修改時間),與前一份快照比對(工單_20261017_制度合併與資料中心整理 第七項 3)。
列出:新增、改名(消失的檔與新增的檔大小與修改時間都相同 → 判改名)、變大。
標紅:根目錄多檔(五個主檔以外的新檔)、主檔變大超過 30%(往來 022 第一項第 15 筆;30% 以內只記不紅)、1_規格 多檔。結果一行併進回報第一行:
    dc_snapshot:新增 N / 改名 N / 變大 N;紅:…(或「紅:無」)
快照存 3_過程\\dc_snapshot\\<YYYYMMDD>.json.gz(同一天重跑覆寫當天那份 —— 它是工具的狀態檔,不是產出檔)。
用法:python tools/dc_snapshot.py [--dc 路徑] [--snapdir 路徑] [--today YYYYMMDD]
有紅 → exit 1。
"""
import argparse
import datetime
import gzip
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
MAIN = ['00_中樞必讀.md', '00_流程_從0到驗收完成.md', '00_中樞工作法.md', '00_任務順序.md', '00_現在狀態.md']
ROOT_OK = ['00_事實表.md', '00_心跳.md']     # 主檔以外准放根目錄的(往來 006 第二項、012 第一項 B)
MAIN_GROW_RED = 0.30                          # 主檔變大超過 30% 才紅(往來 022 第一項第 15 筆;中樞定的值)
SKIP_DIRS = {'dc_snapshot', '.git'}


def snap(dc):
    out = {}
    for root, dirs, files in os.walk(dc):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            p = os.path.join(root, f)
            try:
                s = os.stat(p)
            except OSError:
                continue
            out[os.path.relpath(p, dc)] = [s.st_size, int(s.st_mtime)]
    return out


def compare(old, new):
    added = sorted(set(new) - set(old))
    gone = sorted(set(old) - set(new))
    key_gone = {}
    for g in gone:
        key_gone.setdefault(tuple(old[g]), []).append(g)
    renamed, really_new = [], []
    for a in added:
        k = tuple(new[a])
        if key_gone.get(k):
            renamed.append((key_gone[k].pop(0), a))
        else:
            really_new.append(a)
    grown = sorted(p for p in set(old) & set(new) if new[p][0] > old[p][0])
    red = []
    root_new = [a for a in really_new + [r[1] for r in renamed] if os.sep not in a and a not in MAIN and a not in ROOT_OK]
    if root_new:
        red.append('根目錄多檔 %s' % root_new[:5])
    # 2026-10-20 改(往來 022 第一項第 15 筆中樞裁定):主檔與前一次快照比變大超過 30% 才紅;30% 以內只記(列在「變大」)不紅
    main_grown = [p for p in grown if p in MAIN and new[p][0] > old[p][0] * (1 + MAIN_GROW_RED)]
    if main_grown:
        red.append('主檔變大 %s' % ['%s %d→%d' % (p, old[p][0], new[p][0]) for p in main_grown])
    spec_new = [a for a in really_new if a.startswith('1_規格' + os.sep)]
    if spec_new:
        red.append('1_規格 多檔 %s' % spec_new[:5])
    return really_new, renamed, grown, red


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dc', default=r'D:\smartpn-datacenter\DC')
    ap.add_argument('--snapdir')
    ap.add_argument('--today', default=datetime.date.today().strftime('%Y%m%d'))
    a = ap.parse_args()
    sd = a.snapdir or os.path.join(a.dc, '3_過程', 'dc_snapshot')
    os.makedirs(sd, exist_ok=True)
    cur = snap(a.dc)
    prev = sorted(f for f in os.listdir(sd) if f.endswith('.json.gz') and f[:8] < a.today)
    with gzip.open(os.path.join(sd, a.today + '.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump(cur, f, ensure_ascii=False)
    res_p = os.path.join(sd, a.today + '_result.json')     # preflight 第 9 項讀這一份(今天有沒有跑、紅了什麼)
    if not prev:
        line = 'dc_snapshot:第一份快照(%d 檔),沒有前一日可比' % len(cur)
        json.dump({'day': a.today, 'line': line, 'red': []}, open(res_p, 'w', encoding='utf-8'), ensure_ascii=False)
        print(line)
        return
    with gzip.open(os.path.join(sd, prev[-1]), 'rt', encoding='utf-8') as f:
        old = json.load(f)
    new, ren, grown, red = compare(old, cur)
    line = 'dc_snapshot(對 %s):新增 %d / 改名 %d / 變大 %d;紅:%s' % (prev[-1][:8], len(new), len(ren), len(grown), ';'.join(red) or '無')
    json.dump({'day': a.today, 'line': line, 'red': red}, open(res_p, 'w', encoding='utf-8'), ensure_ascii=False)
    print(line)
    for x in new[:20]:
        print('  新增', x)
    for x in ren[:20]:
        print('  改名 %s → %s' % x)
    for x in grown[:20]:
        print('  變大 %s %d→%d' % (x, old[x][0], cur[x][0]))
    sys.exit(1 if red else 0)


if __name__ == '__main__':
    main()
