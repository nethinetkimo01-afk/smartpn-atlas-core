# -*- coding: utf-8 -*-
r"""裁定② a/b：把「畫面 189.00 vs 編製表 29.24」的差額**拆到每一條原因**。唯讀。

畫面口徑（`ie_cell_detail.html::calcZoneTotals`，原文）：
    seen=Set(); for row: if row.group_info → 該 group_id 只加一次 group_info.headcount
                         else            → 加 row.actual_operators
編製表口徑（`database.py::zone_actual` + 其 ie_rows 查詢，原文）：
    SELECT ... FROM ie_process ip JOIN ob_articles oa ...
     WHERE flag 非 deleted
       AND (ip.standard_time > 0 OR ip.actual_operators > 0)     ← 嫌疑 B
       AND <只讀鎖定版>                                          ← 嫌疑 C
    → Σ (actual_operators or 0)                                  ← 嫌疑 A：完全不看合併

本檔逐條算出 A/B/C 各貢獻多少，**不猜**。
"""
import os
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FIX = os.environ.get('ATLAS_FIXTURE_DB',
                     r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')

STITCH = ('主流', '支流', '電腦針車')
ASSEM = ('成型主區', '成型')
STF = ('水洗', '照射', '打粗', '貼底')
TARGET_ZONES = set(STITCH + ASSEM + STF)

print('=' * 100)
print('裁定② a/b：合併人數差額歸因（129 真庫唯讀）')
print('=' * 100)

c = sqlite3.connect('file:%s?mode=ro' % FIX.replace('\\', '/'), uri=True)
c.row_factory = sqlite3.Row

print('\n── 0. ie_process 有沒有 post 欄群（判「漏了 post」這個嫌疑）──')
cols = [r[1] for r in c.execute('PRAGMA table_info(ie_process)')]
post_cols = [x for x in cols if x.startswith('post_')]
print('   ie_process 欄數 = %d；post_* 欄 = %s' % (len(cols), post_cols or '**一個都沒有**'))
print('   → 舊 ART 層%s post 欄群，∴「漏了 post」在這一層%s'
      % (('有' if post_cols else '根本沒有'), ('要查' if post_cols else '不成立')))

print('\n── 1. 鎖定版過濾（嫌疑 C）影響多少列 ──')
tot = c.execute("SELECT COUNT(*) FROM ie_process WHERE flag IS NULL OR flag!='deleted'").fetchone()[0]
print('   ie_process 非 deleted 總列數 = %d' % tot)
try:
    stg = c.execute("SELECT COUNT(*) FROM ie_stage").fetchone()[0]
    lk = c.execute("SELECT COUNT(*) FROM ie_stage WHERE COALESCE(is_locked,0)=1").fetchone()[0]
    print('   ie_stage 總數 = %d／其中鎖定版 = %d' % (stg, lk))
except Exception as e:
    print('   ie_stage 查詢失敗：%s' % e)

print('\n── 2. `(standard_time>0 OR actual_operators>0)` 過濾（嫌疑 B）擋掉多少列 ──')
blocked = c.execute(
    "SELECT COUNT(*) FROM ie_process WHERE (flag IS NULL OR flag!='deleted') "
    "AND NOT (COALESCE(standard_time,0)>0 OR COALESCE(actual_operators,0)>0)").fetchone()[0]
print('   被這條 WHERE 擋掉的列 = %d（占非 deleted 的 %.1f%%）' % (blocked, 100.0 * blocked / max(tot, 1)))

print('\n── 3. 逐 zone 對算：畫面口徑 vs 編製表口徑（只看針車/成型/STF）──')
# 群組表：(header_id, zone) → [(group_id, headcount, pids)]
groups = {}
for g in c.execute('SELECT id, header_id, segment, zone, process_ids, headcount FROM ie_process_group'):
    try:
        pids = set(json.loads(g['process_ids'] or '[]'))
    except Exception:
        pids = set()
    groups.setdefault((g['header_id'], g['zone']), []).append(
        {'gid': g['id'], 'hc': g['headcount'], 'pids': pids})

rows = c.execute(
    "SELECT id, header_id, zone, standard_time, actual_operators, flag "
    "FROM ie_process WHERE (flag IS NULL OR flag!='deleted')").fetchall()

scr = bian = 0.0          # 畫面口徑 / 編製表口徑（同樣的列集合，只差合併處理）
bian_filtered = 0.0       # 再加上編製表那條 WHERE 過濾
per_zone = {}
by_hdr_zone = {}
for r in rows:
    if r['zone'] not in TARGET_ZONES:
        continue
    by_hdr_zone.setdefault((r['header_id'], r['zone']), []).append(r)

for (hid, zone), rs in by_hdr_zone.items():
    gs = groups.get((hid, zone), [])
    pid2g = {}
    for g in gs:
        for p in g['pids']:
            pid2g[p] = g
    seen = set()
    s_scr = s_bian = s_bianf = 0.0
    for r in rs:
        a = r['actual_operators'] or 0
        st = r['standard_time'] or 0
        # 編製表：不看合併，逐列加
        s_bian += float(a)
        if st > 0 or a > 0:
            s_bianf += float(a)
        # 畫面：有群組 → 該群只加一次 headcount；沒群組 → 加自己的
        g = pid2g.get(r['id'])
        if g:
            if g['gid'] not in seen:
                seen.add(g['gid'])
                if g['hc'] is not None:
                    s_scr += float(g['hc'])
        else:
            s_scr += float(a)
    scr += s_scr; bian += s_bian; bian_filtered += s_bianf
    z = per_zone.setdefault(zone, [0.0, 0.0, 0.0])
    z[0] += s_scr; z[1] += s_bian; z[2] += s_bianf

print('   %-14s %12s %14s %16s %12s' % ('zone', '畫面口徑', '編製表(不濾)', '編製表(含WHERE)', '差(畫面-表)'))
for z in sorted(per_zone, key=lambda k: -per_zone[k][0]):
    v = per_zone[z]
    print('   %-14s %12.2f %14.2f %16.2f %12.2f' % (z, v[0], v[1], v[2], v[0] - v[2]))
print('   %-14s %12.2f %14.2f %16.2f %12.2f' % ('合計', scr, bian, bian_filtered, scr - bian_filtered))

print('\n── 4. 歸因（把差額拆開）──')
print('   總差額（畫面 − 編製表含WHERE） = %+.2f' % (scr - bian_filtered))
print('     · A 沒處理合併（畫面用 group.headcount，編製表用逐列 actual）= %+.2f'
      % (scr - bian))
print('     · B `(std>0 OR act>0)` WHERE 又擋掉                        = %+.2f'
      % (bian - bian_filtered))
print('     · C 鎖定版過濾：本檔用「全部非 deleted」為基準，'
      '編製表另有 locked 過濾（見上方 ie_stage 統計）')
print('   ★注意：以上未套 locked 過濾，∴ 編製表實跑值會**再低於**本檔的「編製表(含WHERE)」。')

print('\n── 5. 抽樣：差最大的 5 個 (header, zone) ──')
diffs = []
for (hid, zone), rs in by_hdr_zone.items():
    gs = groups.get((hid, zone), [])
    if not gs:
        continue
    pid2g = {}
    for g in gs:
        for p in g['pids']:
            pid2g[p] = g
    seen = set(); a_scr = a_bian = 0.0
    for r in rs:
        a = r['actual_operators'] or 0
        a_bian += float(a)
        g = pid2g.get(r['id'])
        if g:
            if g['gid'] not in seen:
                seen.add(g['gid'])
                if g['hc'] is not None:
                    a_scr += float(g['hc'])
        else:
            a_scr += float(a)
    diffs.append((abs(a_scr - a_bian), hid, zone, len(rs), len(gs), a_scr, a_bian))
diffs.sort(reverse=True)
for d in diffs[:5]:
    print('     header=%-5d zone=%-10s %d列 %d群  畫面=%-7.2f 編製表=%-7.2f 差=%+.2f'
          % (d[1], d[2], d[3], d[4], d[5], d[6], d[5] - d[6]))
c.close()
print('=' * 100)
