# -*- coding: utf-8 -*-
r"""產「缺欄 × schema 有/無」對照表 → `00_HANDOFF/IE_80COL_GAP.csv`。**只查不改。**

★中樞 2026-08-07 裁定分兩批：
    **A 批 ＝ schema 已有** → 只改 `get_zone_cols()` 的欄清單，**不動 schema**
    **B 批 ＝ schema 沒有** → 才 `ALTER TABLE`

★**本檔只列「中樞逐項點名、且判得出來」的缺欄**：
  目標產能(EOLR)／序號／備註／設備種類。
  中樞另外點名的「電腦針車缺 12 欄／ATOM 缺 9 欄／裁斷機缺 6 欄」**本檔列不出來**——
  那要對照 `IE_標準格式.csv`，而該檔在本機 D:／桌面／Downloads **全都找不到**
  （2026-08-07 實搜）。∴ 那 27 欄一律標 `需標準格式檔`，**不猜欄名**。

欄位：`分頁,分區,缺的欄(中樞用語),對應欄名(schema),schema有無,批次,說明`
"""
import argparse
import csv
import io
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import database as db          # noqa: E402

# 中樞用語 → schema 欄名。★`目標產能(EOLR)` 對到 `eolr`：中樞 1-4 已裁
#   「用 model_ie_process.eolr，不新建段層表」。★`序號` 對到 `seq`，但 1-3 已裁
#   「即時算、不存欄位」→ 它**不該進 get_zone_cols 的資料欄**，只在渲染時產生。
NAMED = [
    ('目標產能(EOLR)', 'eolr',
     '中樞1-4裁：用 model_ie_process.eolr，段層顯示取該段任一列的 eolr'),
    ('序號', 'seq',
     '中樞1-3裁：**即時算不存欄位**（現況同分區 seq 重複 1957 組）→ 渲染層產生，不進資料欄'),
    ('備註', 'remark', ''),
    ('設備種類', 'equipment_type',
     '中樞1-5裁：二層下拉；Cutting 段字典無資料→顯示空清單+「尚未建機種」提示，不擋輸入'),
]

# 中樞點名但需要標準格式檔才列得出欄名的
NEED_SPEC = [('stitching', '電腦針車', 12), ('cutting', 'ATOM', 9), ('cutting', '裁斷機', 6)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB')
                    or r'C:\Users\jim\AppData\Local\Temp\layout_sandbox_5010.db')
    ap.add_argument('--out', default=os.path.join(ROOT, '00_HANDOFF', 'IE_80COL_GAP.csv'))
    a = ap.parse_args()

    c = sqlite3.connect('file:' + a.db.replace('\\', '/') + '?mode=ro', uri=True)
    c.execute('PRAGMA query_only = ON')
    schema = {r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')}
    zones_db = c.execute('SELECT DISTINCT segment, zone FROM ie_process '
                         'ORDER BY segment, zone').fetchall()
    c.close()

    rows, stat = [], {'A': 0, 'B': 0, 'N': 0, 'skip': 0}
    for seg, zone in zones_db:
        try:
            cur = db.get_zone_cols(seg, zone) or []
        except Exception:
            cur = []
        if not cur:
            rows.append([seg, zone, '(整區)', '', '', '', 'get_zone_cols 回 None → D-1 fail-loud，不列缺欄'])
            stat['skip'] += 1
            continue
        for label, col, note in NAMED:
            if col in cur:
                continue                      # 這一區本來就有 → 不是缺欄
            if label == '序號':
                batch, have = 'N', 'schema有(seq)' if 'seq' in schema else 'schema無'
            elif col in schema:
                batch, have = 'A', 'schema有'
            else:
                batch, have = 'B', 'schema無'
            stat[batch] += 1
            rows.append([seg, zone, label, col, have, batch, note])

    for seg, zone, n in NEED_SPEC:
        rows.append([seg, zone, '(中樞點名缺 %d 欄)' % n, '', '', '需標準格式檔',
                     'IE_標準格式.csv 在本機找不到（D:／桌面／Downloads 全搜）→ 不猜欄名'])

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with io.open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '缺的欄(中樞用語)', '對應欄名(schema)',
                    'schema有無', '批次', '說明'])
        w.writerows(rows)

    print('[OK] 寫出 %s（%d 列）' % (a.out, len(rows)))
    print('  A 批（schema 已有 → 只改 get_zone_cols 欄清單）：%d 格' % stat['A'])
    print('  B 批（schema 沒有 → 才 ALTER TABLE）        ：%d 格' % stat['B'])
    print('  N 批（中樞裁定不進資料欄，渲染層產生）        ：%d 格' % stat['N'])
    print('  get_zone_cols 回 None 的分區（不列缺欄）      ：%d 區' % stat['skip'])
    print('  另有 3 區需 IE_標準格式.csv 才列得出欄名（27 欄，未猜）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
