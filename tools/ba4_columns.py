# -*- coding: utf-8 -*-
"""B-A 第四批(B 線工單第六項「開工前必做:逐欄列出分類表」):沿用 c9_acceptance.measure_all 在沙盒真畫面量一次,
輸出每一欄的分類(數字 / 文字 / 操作,由畫面內容判,不讀程式給的 class)與量到的 computed text-align。類 4 重活,經 heavy.py 起。
輸出:argv[1] 資料夾下 ba4_逐欄分類表.json 與 ba4_逐欄分類表.md。5140 本體不動(沙盒 = station.db 線上複本 + 另一埠)。
"""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
BOX = r'D:\smartpn-datacenter\DC\9_待刪\ba4_box'


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(BOX, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    import c9_acceptance as C9
    import lc_acceptance as LA
    tmp = tempfile.mkdtemp(prefix='ba4_', dir=BOX)
    srv = LA.Srv(ROOT, 5878, tmp)
    try:
        out = C9.measure_all(srv, None, '正向')
    finally:
        srv.stop()
    rows = []
    for grp in ('list', 'edit'):
        for m in out.get(grp) or []:
            for t, c, head, kind, tas in C9.summarize(m):
                rows.append({'頁': grp if grp != 'list' else 'IE 總表', '表/頁簽': t, '欄序': c, '表頭': head, '分類': kind,
                             '量到的對齊': list(tas), '應為': C9.WANT[kind], '合': list(tas) == [C9.WANT[kind]]})
    lc = out.get('lc')
    if lc and 'cols' not in lc:
        # LC 表的量測形狀不同(表頭一列 + 逐格),照 c9 判法:A~D 文字、E~L 數字(lc_acceptance.FIELD 欄序)
        th = lc.get('th') or []
        for i, h in enumerate(LA.HEAD):
            kind = 'txt' if i < C9.LC_TEXT else 'num'
            tas = sorted(set(row[i][1] for row in (lc.get('td') or []) if i < len(row)))
            th_ta = th[i] if i < len(th) else '?'
            rows.append({'頁': 'LC 成本表', '表/頁簽': '內容(表頭量到 %s)' % th_ta, '欄序': i, '表頭': h, '分類': kind,
                         '量到的對齊': tas, '應為': C9.WANT[kind], '合': tas == [C9.WANT[kind]] and th_ta == 'center'})
        lc = None
    if lc:
        for t, c, head, kind, tas in C9.summarize(lc):
            rows.append({'頁': 'LC 成本表', '表/頁簽': t, '欄序': c, '表頭': head, '分類': kind,
                         '量到的對齊': list(tas), '應為': C9.WANT[kind], '合': list(tas) == [C9.WANT[kind]]})
    # 同一頁同一表頭只留一列(編輯頁 8 頁、總表 5 頁簽會重複)
    seen, uniq = set(), []
    for r in rows:
        k = (r['頁'], r['表頭'], r['分類'], tuple(r['量到的對齊']))
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    json.dump({'rows': rows, 'unique': uniq, 'n_models': out.get('n_models')}, open(os.path.join(out_dir, 'ba4_逐欄分類表.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    with open(os.path.join(out_dir, 'ba4_逐欄分類表.md'), 'w', encoding='utf-8') as f:
        f.write('# B-A 第四批 · 逐欄分類表(真畫面量,%d 列;同頁同表頭同結果併成一列)\n\n' % len(uniq))
        f.write('| 頁 | 表/頁簽 | 表頭 | 分類 | 量到的對齊 | 應為 | 合 |\n|---|---|---|---|---|---|---|\n')
        for r in uniq:
            f.write('| %s | %s | %s | %s | %s | %s | %s |\n' % (r['頁'], r['表/頁簽'], (r['表頭'] or '').replace('|', '/'), r['分類'],
                                                         '、'.join(r['量到的對齊']), r['應為'], '是' if r['合'] else '**否**'))
    bad = [r for r in uniq if not r['合']]
    print('逐欄(去重後)%d 欄,不合 %d 欄;原始 %d 列' % (len(uniq), len(bad), len(rows)))
    for r in bad[:20]:
        print('  不合', r)
    print('BA4_DONE')
    return 0


if __name__ == '__main__':
    sys.exit(main())
