# -*- coding: utf-8 -*-
r"""Q-B 實查（決定性）：畫面口徑 vs 編製表口徑，在 129 真庫上逐格對算。**唯讀，只查不改。**

畫面（`ie_cell_detail.html`）：合併群組的人數**只計一次**（＝ `ie_process_group.headcount`）。
編製表（`database.py::zone_actual`）：`Σ ie_process.actual_operators`，**完全不看群組**。
∴ 只要有合併存在，兩邊就會給出不同的數字。本檔把差多少算出來。
"""
import io
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FIX = os.environ.get('ATLAS_FIXTURE_DB',
                     r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')

print('=' * 96)
print('Q-B：合併人數 —— 畫面口徑 vs 編製表口徑（129 真庫唯讀）')
print('fixture = %s' % FIX)
print('=' * 96)

if not os.path.exists(FIX):
    print('fixture 不存在，停。'); sys.exit(2)

c = sqlite3.connect('file:%s?mode=ro' % FIX.replace('\\', '/'), uri=True)
c.row_factory = sqlite3.Row

print('\n-- 1. 合併群組總覽 --')
n = c.execute('SELECT COUNT(*) FROM ie_process_group').fetchone()[0]
print('   ie_process_group 筆數 = %d' % n)
for r in c.execute('SELECT segment, COUNT(*) n FROM ie_process_group '
                   'GROUP BY segment ORDER BY n DESC'):
    print('     segment=%-12s %d 群' % (r['segment'], r['n']))
print('   ★headcount 為 NULL 的群數 = %d'
      % c.execute('SELECT COUNT(*) FROM ie_process_group WHERE headcount IS NULL').fetchone()[0])

print('\n-- 2. 逐群比對：群組 headcount  vs  該群各列 actual_operators 之和 --')
diff_rows, same, nullhc, tot_hc, tot_sum = [], 0, 0, 0.0, 0.0
for g in c.execute('SELECT id, header_id, segment, zone, process_ids, headcount '
                   'FROM ie_process_group ORDER BY id'):
    try:
        pids = json.loads(g['process_ids'] or '[]')
    except Exception:
        pids = []
    if not pids:
        continue
    qs = ','.join('?' * len(pids))
    rows = c.execute('SELECT id, actual_operators FROM ie_process WHERE id IN (%s)' % qs,
                     pids).fetchall()
    s = sum((r['actual_operators'] or 0) for r in rows)
    hc = g['headcount']
    if hc is None:
        nullhc += 1
        continue
    tot_hc += float(hc); tot_sum += float(s)
    if abs(float(hc) - float(s)) > 1e-9:
        diff_rows.append((g['id'], g['header_id'], g['segment'], g['zone'],
                          len(pids), hc, s))
    else:
        same += 1

print('   兩邊相等的群 = %d' % same)
print('   兩邊不同的群 = %d' % len(diff_rows))
print('   headcount 為 NULL（畫面顯示空，編製表照樣加原值）= %d' % nullhc)
print('   ★合計：畫面口徑 Σheadcount = %.4f ／ 編製表口徑 Σactual = %.4f ／ 差 = %+.4f'
      % (tot_hc, tot_sum, tot_hc - tot_sum))
print('\n   前 15 筆不一致（group_id / header / 段 / 分區 / 幾道 / 畫面 / 編製表）：')
for d in diff_rows[:15]:
    print('     g%-5d h%-5d %-10s %-14s %d道  畫面=%-8s 編製表=%-8s 差=%+.3f'
          % (d[0], d[1], d[2], (d[3] or '')[:14], d[4], d[5], d[6], float(d[5]) - float(d[6])))

print('\n-- 3. 影響面：合併只在針車/成型才會影響編製表（裁斷走理論人數）--')
for r in c.execute("SELECT segment, zone, COUNT(*) n FROM ie_process_group "
                   "GROUP BY segment, zone ORDER BY n DESC LIMIT 12"):
    print('     %-12s %-16s %d 群' % (r['segment'], (r['zone'] or '')[:16], r['n']))

print('\n-- 4. ie_group_headcount 子表在真庫存不存在（B3-3 是新加的）--')
t = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ie_group_headcount'"
              ).fetchone()
print('   129 真庫有 ie_group_headcount 嗎：%s' % ('有' if t else '**沒有**（由 migrate 建，尚未落到 129）'))

print('\n-- 5. 新 Model 層有沒有合併（本輪 M032 動的是這一層）--')
for tb in ('model_ie_process', 'model', 'model_ie_group'):
    e = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tb,)).fetchone()
    print('   129 真庫有 %-20s ：%s' % (tb, '有' if e else '沒有'))
c.close()
print('=' * 96)
