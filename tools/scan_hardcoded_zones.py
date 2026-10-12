# -*- coding: utf-8 -*-
"""寫死分區數 / 分區名清單 掃描(中樞 20261012_1045 條 3;C-1415)。
來源只有一個:ie_excel_source.expected_zones()(⑦對照表 + 已核准修正單覆蓋層)。本工具找出『不是從來源讀、而是寫死』的地方:
  A 區數寫死:`== 23` / `要 23` / `23 個分區` / `23 區` / `共 23` … 以及 24 / 18 / 19 / 22(歷代寫死過的數字)緊鄰『分區/區/zone』
  B 分區名清單寫死:同一個字串/清單裡出現 ≥ 4 個不同的分區名(裁斷機/裁斷手工/ATOM/EMMA/Laser/YINGHUI/移印/轉印/品包/其它直工/針車主流/…)
輸出:清單(每檔命中行),時間戳不覆寫;分類:程式(後端)/頁面/測試/腳本。  python tools/scan_hardcoded_zones.py
合法例外(不當寫死):ie_excel_source.py 本身(來源)、database.py 的 ZONE_ALIAS/CUTTING_ZONE_TYPE(分區→型別/舊名對照表,不是『清單與區數』;另列)。
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'flask_backend'))
from _outname import stamped  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\測試產物\寫死分區_20261012'
ZN = ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '品包', '其它直工',
      '針車主流', '針車支流', '折边', '電腦針車', '成型主流', '成型支流', '成型UV', '打粗', '水洗', '照射', '貼底']
NUM = re.compile(r'(?<![\d.])(18|19|22|23|24)(?![\d.])\s*(個分區|個區|區|分區|zones?)|(==|!=|>=|<=)\s*(18|19|22|23|24)\b.{0,40}zone|zone.{0,40}(==|!=)\s*(18|19|22|23|24)\b|要\s*(18|19|22|23|24)\b|(18|19|22|23|24)\s*個分區|共\s*(18|19|22|23|24)\s*(個|區)', re.I)
SKIP_DIRS = {'_devstation', '.git', '__pycache__', 'node_modules'}
SKIP_PART = ('first_boot_rollback', 'update_stage', os.sep + 'data' + os.sep)
SOURCE_OK = {os.path.join('flask_backend', 'ie_excel_source.py'), os.path.join('tools', 'scan_hardcoded_zones.py'),
             os.path.join('tools', 'gen_golden_rewrite_20261012.py')}

rows = []
for dp, dn, fn in os.walk(ROOT):
    dn[:] = [d for d in dn if d not in SKIP_DIRS]
    if any(x in dp + os.sep for x in SKIP_PART):
        continue
    for f in fn:
        ext = os.path.splitext(f)[1].lower()
        if ext not in ('.py', '.html', '.js'):
            continue
        p = os.path.join(dp, f)
        rel = os.path.relpath(p, ROOT)
        if rel in SOURCE_OK:
            continue
        try:
            lines = open(p, encoding='utf-8', errors='replace').read().splitlines()
        except OSError:
            continue
        a, b = [], []
        for i, ln in enumerate(lines, 1):
            t = ln.strip()
            if t.startswith(('#', '//', '*', '/*')):
                continue
            if NUM.search(ln):
                a.append((i, t[:110]))
            k = sum(1 for z in ZN if z in ln)
            if k >= 4:
                b.append((i, '[%d 個分區名] %s' % (k, t[:100])))
        if a or b:
            rows.append((rel, a, b))
cat = {'後端(flask_backend/*.py,非 tests)': [], '頁面(html/js)': [], '測試(flask_backend/tests)': [], '腳本/工具/舊 sim(其餘)': []}
for rel, a, b in rows:
    if rel.startswith('flask_backend' + os.sep + 'tests'):
        k = '測試(flask_backend/tests)'
    elif rel.startswith('flask_backend'):
        k = '後端(flask_backend/*.py,非 tests)'
    elif rel.endswith(('.html', '.js')):
        k = '頁面(html/js)'
    else:
        k = '腳本/工具/舊 sim(其餘)'
    cat[k].append((rel, a, b))
L = ['# 寫死分區數 / 分區名清單 掃描 · 2026-10-12(中樞 1045 條 3)\n',
     '> 來源只有一個:`ie_excel_source.expected_zones()`(⑦對照表 + 已核准修正單覆蓋層,每區帶來源標籤)。掃描工具 `tools/scan_hardcoded_zones.py` 可重跑。',
     '> A = 區數寫死(23/24/18/19/22 緊鄰分區字樣);B = 同一行出現 ≥4 個分區名(清單寫死)。已略過註解行。\n']
tot_a = tot_b = 0
for k, v in cat.items():
    L.append('## %s' % k)
    L.append('| 檔 | A 區數寫死 | B 分區名清單寫死 | 命中行(前 3) |\n|---|---:|---:|---|')
    for rel, a, b in sorted(v, key=lambda x: -(len(x[1]) + len(x[2]))):
        tot_a += len(a); tot_b += len(b)
        L.append('| `%s` | %d | %d | %s |' % (rel, len(a), len(b), '<br>'.join(('L%d %s' % (i, t)).replace('|', '/') for i, t in (a + b)[:3])))
    L.append('')
L.append('**合計:A 區數寫死 %d 行;B 分區名清單寫死 %d 行**' % (tot_a, tot_b))
os.makedirs(OUT, exist_ok=True)
p = stamped(os.path.join(OUT, '寫死分區清單.md'))
open(p, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('輸出:', p)
for k, v in cat.items():
    print('%-34s 檔 %3d  A %4d  B %4d' % (k, len(v), sum(len(x[1]) for x in v), sum(len(x[2]) for x in v)))
print('合計 A %d  B %d' % (tot_a, tot_b))
