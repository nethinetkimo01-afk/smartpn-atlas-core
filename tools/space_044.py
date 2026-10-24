# -*- coding: utf-8 -*-
"""往來 044 第一項:Drive 空間盤點(只讀 stat,不讀內容、不動任何檔)。

用法:python tools/space_044.py <輸出 md 路徑>
輸出檔已存在 ⇒ 拒絕(不原地覆寫產出檔)。
"""
import os
import re
import sys
import time
from collections import defaultdict

ROOT = r'D:\smartpn-datacenter'
DC = os.path.join(ROOT, 'DC')
EXTS = ['.png', '.jpg', '.json', '.jsonl', '.md', '.py', '.pyc', '.db', '.zip', '.xlsx']
DC_LAYERS = ['0_原始檔_Jim', '1_規格', '2_指令', '3_過程', '4_參考', '5_產出', '9_待刪', '9_歸檔']
SNAP_RE = re.compile(r'^\d{8}_C\d+__')
DATE_RE = re.compile(r'^\d{8}_')


def is_junk(name, rel_parts):
    low = name.lower()
    if '__pycache__' in rel_parts:
        return '__pycache__'
    if low.endswith('.pyc'):
        return '.pyc'
    if low.endswith('.tmp'):
        return '.tmp'
    if low.endswith('.bak'):
        return '.bak'
    if low.endswith('.orig'):
        return '.orig'
    if re.search(r'\.py\._c.*_before$', low):
        return '.py._c*_before'
    if low.endswith('_before'):
        return '*_before'
    return None


def mb(n):
    return f'{n / 1048576:,.1f} MB'


def main():
    out = sys.argv[1]
    if os.path.exists(out):
        print('輸出檔已存在,拒絕覆寫:', out)
        return 2
    t0 = time.time()
    files = []          # (rel, size)
    dir_tot = defaultdict(lambda: [0, 0])   # rel dir -> [bytes, files](累計子樹)
    errs = 0
    for dp, dns, fns in os.walk(ROOT):
        rel_dir = os.path.relpath(dp, ROOT)
        parts = [] if rel_dir == '.' else rel_dir.split(os.sep)
        for fn in fns:
            p = os.path.join(dp, fn)
            try:
                sz = os.lstat(p).st_size
            except OSError:
                errs += 1
                continue
            rel = os.path.join(rel_dir, fn) if parts else fn
            files.append((rel, sz))
            for i in range(0, len(parts) + 1):
                key = os.sep.join(parts[:i]) if i else '.'
                dir_tot[key][0] += sz
                dir_tot[key][1] += 1

    total_b, total_n = dir_tot['.']
    L = []
    L.append('# 044 第一項 · 空間盤點(2026-10-24)')
    L.append('')
    L.append(f'> 量法:`tools\\space_044.py`,`os.walk` + `os.lstat`(只讀檔案大小,不讀內容、不動任何檔)。'
             f'量測時間 {time.strftime("%Y-%m-%d %H:%M:%S")}(本機),耗時 {time.time() - t0:.1f} 秒;stat 失敗 {errs} 檔。')
    L.append('> 大小一律是本機檔案位元組數(MB = 1,048,576 b),**不是 Drive 端數字**(第 8 表另列)。')
    L.append('')

    # 1
    L.append('## 表 1 · 總大小與檔數')
    L.append('')
    L.append('| 範圍 | 大小 | 位元組 | 檔數 |')
    L.append('|---|---:|---:|---:|')
    g = dir_tot.get('.git', [0, 0])
    L.append(f'| `D:\\smartpn-datacenter\\` 全部 | {mb(total_b)} | {total_b:,} | {total_n:,} |')
    L.append(f'| 其中 `.git\\` | {mb(g[0])} | {g[0]:,} | {g[1]:,} |')
    L.append(f'| 扣掉 `.git\\` | {mb(total_b - g[0])} | {total_b - g[0]:,} | {total_n - g[1]:,} |')
    d = dir_tot.get('DC', [0, 0])
    L.append(f'| 其中 `DC\\` | {mb(d[0])} | {d[0]:,} | {d[1]:,} |')
    L.append('')

    # 2
    L.append('## 表 2 · 第一層各夾')
    L.append('')
    L.append('### 2-a · `DC\\` 第一層(044 列名的各夾 + 實得其餘)')
    L.append('')
    L.append('| 夾 | 大小 | 檔數 |')
    L.append('|---|---:|---:|')
    dc_entries = sorted(os.listdir(DC))
    dc_root_b = dc_root_n = 0
    for name in DC_LAYERS:
        k = os.path.join('DC', name)
        if os.path.isdir(os.path.join(DC, name)):
            b, n = dir_tot.get(k, [0, 0])
            L.append(f'| `{name}\\` | {mb(b)} | {n:,} |')
        else:
            L.append(f'| `{name}\\` | **不存在**(實得:`DC\\` 底下沒有這個夾) | — |')
    for name in dc_entries:
        full = os.path.join(DC, name)
        if os.path.isdir(full) and name not in DC_LAYERS:
            b, n = dir_tot.get(os.path.join('DC', name), [0, 0])
            L.append(f'| `{name}\\`(044 沒列名) | {mb(b)} | {n:,} |')
        elif os.path.isfile(full):
            dc_root_b += os.lstat(full).st_size
            dc_root_n += 1
    L.append(f'| `DC\\` 根目錄檔 | {mb(dc_root_b)} | {dc_root_n:,} |')
    L.append('')
    L.append('### 2-b · `D:\\smartpn-datacenter\\` 第一層(`DC\\` 外面)')
    L.append('')
    L.append('| 項 | 大小 | 檔數 |')
    L.append('|---|---:|---:|')
    rb = rn = 0
    for name in sorted(os.listdir(ROOT)):
        full = os.path.join(ROOT, name)
        if os.path.isdir(full):
            b, n = dir_tot.get(name, [0, 0])
            L.append(f'| `{name}\\` | {mb(b)} | {n:,} |')
        elif os.path.isfile(full):
            rb += os.lstat(full).st_size
            rn += 1
    L.append(f'| 根目錄檔(`DC\\` 外面) | {mb(rb)} | {rn:,} |')
    L.append('')

    # 3
    L.append('## 表 3 · 前 30 大單一檔')
    L.append('')
    L.append('| # | 路徑(相對 `D:\\smartpn-datacenter\\`) | 大小 |')
    L.append('|---:|---|---:|')
    for i, (rel, sz) in enumerate(sorted(files, key=lambda x: -x[1])[:30], 1):
        L.append(f'| {i} | `{rel}` | {mb(sz)} |')
    L.append('')

    # 4
    L.append('## 表 4 · 前 30 大資料夾(第二、三層;層數相對 `D:\\smartpn-datacenter\\`,`DC\\x` = 第二層)')
    L.append('')
    L.append('| # | 資料夾 | 層 | 大小 | 檔數 |')
    L.append('|---:|---|---:|---:|---:|')
    cand = [(k, v) for k, v in dir_tot.items() if k != '.' and len(k.split(os.sep)) in (2, 3)]
    for i, (k, v) in enumerate(sorted(cand, key=lambda x: -x[1][0])[:30], 1):
        L.append(f'| {i} | `{k}\\` | {len(k.split(os.sep))} | {mb(v[0])} | {v[1]:,} |')
    L.append('')
    L.append('### 4-b · 同上,但不含 `.git\\` 內部')
    L.append('')
    L.append('| # | 資料夾 | 層 | 大小 | 檔數 |')
    L.append('|---:|---|---:|---:|---:|')
    cand2 = [(k, v) for k, v in cand if k.split(os.sep)[0] != '.git']
    for i, (k, v) in enumerate(sorted(cand2, key=lambda x: -x[1][0])[:30], 1):
        L.append(f'| {i} | `{k}\\` | {len(k.split(os.sep))} | {mb(v[0])} | {v[1]:,} |')
    L.append('')

    # 5
    L.append('## 表 5 · 按副檔名彙總(不含 `.git\\` 內部;`.git\\` 單獨一列)')
    L.append('')
    ext_tot = defaultdict(lambda: [0, 0])
    git_b = git_n = 0
    for rel, sz in files:
        if rel.split(os.sep)[0] == '.git':
            git_b += sz
            git_n += 1
            continue
        e = os.path.splitext(rel)[1].lower()
        key = e if e in EXTS else '其他'
        ext_tot[key][0] += sz
        ext_tot[key][1] += 1
    L.append('| 副檔名 | 檔數 | 大小 |')
    L.append('|---|---:|---:|')
    for e in EXTS + ['其他']:
        b, n = ext_tot.get(e, [0, 0])
        L.append(f'| `{e}` | {n:,} | {mb(b)} |')
    L.append(f'| `.git\\` 內部(全部) | {git_n:,} | {mb(git_b)} |')
    oth = defaultdict(lambda: [0, 0])
    for rel, sz in files:
        if rel.split(os.sep)[0] == '.git':
            continue
        e = os.path.splitext(rel)[1].lower()
        if e not in EXTS:
            oth[e or '(無副檔名)'][0] += sz
            oth[e or '(無副檔名)'][1] += 1
    L.append('')
    L.append('「其他」前 15 大(依大小):')
    L.append('')
    L.append('| 副檔名 | 檔數 | 大小 |')
    L.append('|---|---:|---:|')
    for e, (b, n) in sorted(oth.items(), key=lambda x: -x[1][0])[:15]:
        L.append(f'| `{e}` | {n:,} | {mb(b)} |')
    L.append('')

    # 6
    L.append('## 表 6 · 暫存與改前備份(不含 `.git\\` 內部)')
    L.append('')
    jt = defaultdict(lambda: [0, 0])
    for rel, sz in files:
        parts = rel.split(os.sep)
        if parts[0] == '.git':
            continue
        k = is_junk(parts[-1], parts[:-1])
        if k:
            jt[k][0] += sz
            jt[k][1] += 1
    L.append('| 類 | 檔數 | 大小 |')
    L.append('|---|---:|---:|')
    sb = sn = 0
    for k in ['__pycache__', '.pyc', '.tmp', '.bak', '.orig', '*_before', '.py._c*_before']:
        b, n = jt.get(k, [0, 0])
        sb += b
        sn += n
        L.append(f'| `{k}` | {n:,} | {mb(b)} |')
    L.append(f'| **合計**(每檔只算一類;`__pycache__` 底下的 .pyc 算在 `__pycache__`) | {sn:,} | {mb(sb)} |')
    L.append('')

    # 7
    L.append('## 表 7 · 檔名帶日期前綴的快照檔(不含 `.git\\` 內部)')
    L.append('')
    sn_b = sn_n = dn_b = dn_n = 0
    snap_dirs = defaultdict(lambda: [0, 0])
    for rel, sz in files:
        parts = rel.split(os.sep)
        if parts[0] == '.git':
            continue
        if SNAP_RE.match(parts[-1]):
            sn_b += sz
            sn_n += 1
            snap_dirs[os.sep.join(parts[:-1])][0] += sz
            snap_dirs[os.sep.join(parts[:-1])][1] += 1
        if DATE_RE.match(parts[-1]):
            dn_b += sz
            dn_n += 1
    L.append('| 型 | 檔數 | 大小 |')
    L.append('|---|---:|---:|')
    L.append(f'| `<8 位日期>_C<號>__…`(044 舉的那一型) | {sn_n:,} | {mb(sn_b)} |')
    L.append(f'| 參考:任何 `<8 位日期>_` 開頭的檔(含正常的日期命名產出,**不等於快照**) | {dn_n:,} | {mb(dn_b)} |')
    L.append('')
    L.append('`<日期>_C<號>__` 型所在資料夾:')
    L.append('')
    L.append('| 資料夾 | 檔數 | 大小 |')
    L.append('|---|---:|---:|')
    for k, (b, n) in sorted(snap_dirs.items(), key=lambda x: -x[1][0])[:30]:
        L.append(f'| `{k}\\` | {n:,} | {mb(b)} |')
    L.append('')

    # 8
    L.append('## 表 8 · Drive 端實際佔用')
    L.append('')
    L.append('| 項 | 值 |')
    L.append('|---|---|')
    L.append('| Google 帳號儲存空間頁面的數字 | **查不到**。執行端沒有登入該頁面的方法(Jim 規定不得有要人輸入的動作),'
             '可用的 Drive 連線工具沒有讀帳號配額的功能。**不得用本機大小代替**,本格留空。 |')
    L.append('')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(L) + '\n')
    print('寫出', out, '總', mb(total_b), total_n, '檔;.git', mb(g[0]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
