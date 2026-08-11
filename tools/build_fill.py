# -*- coding: utf-8 -*-
r"""BUILD FILL —— 依中樞配方（ORDERS.md）產三份填入清單。唯讀輸入，只寫產物。

★三個數字**從產出的檔自己數**，不採信中樞給的 4539 / 2438 / 27。
★分區清單用 **196 欄 / 22 分區** 版；舊 189 欄版漏 `cutting/移印`(6)、`stitching/折边`(9)。
★`assembly/成型` 舊寫法單獨一類 `FAIL-舊寫法`，不併入型別不符
  （地基 1379／1403-1407：非標準寫法，`known_zone()` 走真庫路徑，讀不到回 False/None）。
★`同材共裁` 不處理（F-131：不是 IE 表分區）。
"""
import csv
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter'
SRC = os.path.join(DC, 'IE_真檔填入對照.csv')
STD = os.path.join(DC, 'IE_標準格式.csv')
SYS = os.path.join(DC, 'IE_系統欄位清單.csv')
DIC = os.path.join(DC, '欄位字典.csv')

EMPTY_TOKENS = {'', 'EMPTY', '未查', 'NOT-IN', '—', '-'}
NUM_TYPES = {'小數', '整數'}


def rd(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig')))


def main():
    src, std, sysl, dic = rd(SRC), rd(STD), rd(SYS), rd(DIC)
    files = [k for k in src[0] if re.fullmatch(r'檔\d+', k)]
    print('來源 %d 列 × %d 份真檔 = %d 格' % (len(src), len(files), len(src) * len(files)))

    # 性質：以標準格式為準（配方指定），缺則退回對照表自帶的
    natk = [k for k in std[0] if k.startswith('性質')][0]
    nature = {(r['分頁'], r['分區'], r['欄位名(系統)']): (r[natk] or '').strip()
              for r in std}
    # 系統欄位清單（196）：分區 → 欄集合
    zk = [k for k in sysl[0] if k.startswith('性質')][0]
    zone_cols = {}
    for r in sysl:
        zone_cols.setdefault((r['分頁'], r['分區']), set()).add(r['欄位名(系統)'])
    print('系統欄位清單：%d 分區 / %d 欄' % (len(zone_cols), len(sysl)))
    # 欄位字典：欄 → 型別
    tk = '型別'
    dtype = {(r['欄位名(系統)'] or '').strip(): (r.get(tk) or '').strip() for r in dic}

    manual, check, cannot = [], [], []
    for r in src:
        seg, z, seq, col = r['分頁'], r['分區'], r['道序'], r['欄位名(系統)']
        if z == '同材共裁':                       # F-131，不處理
            continue
        nat = nature.get((seg, z, col)) or (r.get('性質') or '').strip()
        for fkey in files:
            v = (r.get(fkey) or '').strip()
            if v in EMPTY_TOKENS:
                continue
            base = {'來源檔': fkey, '分頁': seg, '分區': z, '道序': seq,
                    '欄位名(系統)': col, '值': v, '性質': nat}
            if nat in ('手工', '下拉'):
                manual.append(base)
                # 預測填不了
                why = []
                if z == '成型':
                    why.append('FAIL-舊寫法')
                elif col not in zone_cols.get((seg, z), set()):
                    why.append('該欄不在系統欄位清單的該分區內')
                t = dtype.get(col, '')
                if t in NUM_TYPES:
                    try:
                        float(v.replace(',', ''))
                    except ValueError:
                        why.append('型別不符（字典＝%s，值非數值）' % t)
                if why:
                    c = dict(base)
                    c['預測原因'] = '；'.join(why)
                    c['系統型別'] = t or '(字典無此欄)'
                    cannot.append(c)
            elif nat == '公式':
                check.append({'來源檔': fkey, '分頁': seg, '分區': z, '道序': seq,
                              '欄位名(系統)': col, '真檔值(期望)': v, '性質': nat})

    def w(path, rows, fields):
        with open(path, 'w', encoding='utf-8-sig', newline='') as f:
            wr = csv.DictWriter(f, fieldnames=fields)
            wr.writeheader()
            wr.writerows(rows)
        print('  ✅ %-26s %d 列' % (os.path.basename(path), len(rows)))

    print('\n產出（數字由產物自己數）：')
    w(os.path.join(DC, 'FILL_手填格清單.csv'), manual,
      ['來源檔', '分頁', '分區', '道序', '欄位名(系統)', '值', '性質'])
    w(os.path.join(DC, 'FILL_核對格清單.csv'), check,
      ['來源檔', '分頁', '分區', '道序', '欄位名(系統)', '真檔值(期望)', '性質'])
    w(os.path.join(DC, 'FILL_預測填不了.csv'), cannot,
      ['來源檔', '分頁', '分區', '道序', '欄位名(系統)', '值', '性質', '預測原因', '系統型別'])

    import collections
    c = collections.Counter(x['預測原因'] for x in cannot)
    print('\n預測填不了的分類：')
    for k, n in c.most_common():
        print('   %-52s %d' % (k[:52], n))
    print('\n★三個數字：手填 %d ／ 核對 %d ／ 預測填不了 %d'
          % (len(manual), len(check), len(cannot)))
    print('  中樞宣稱：4539 ／ 2438 ／ 27')
    return len(manual), len(check), len(cannot)


if __name__ == '__main__':
    main()
