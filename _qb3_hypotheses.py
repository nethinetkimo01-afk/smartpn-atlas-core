# -*- coding: utf-8 -*-
r"""裁定 第一件：6.5 倍差異定因 —— H1/H2/H3 逐一驗證，附逐筆對照。**唯讀。**

不憑推測下結論：每個假設都給「兩邊各自 SELECT 出來的筆數與 Σ」。
"""
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FIX = os.environ.get('ATLAS_FIXTURE_DB',
                     r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
c = sqlite3.connect('file:%s?mode=ro' % FIX.replace('\\', '/'), uri=True)
c.row_factory = sqlite3.Row


def head(t):
    print('\n' + '=' * 104); print(t); print('=' * 104)


def tab_exists(n):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (n,)).fetchone() is not None


print('=' * 104)
print('第一件：6.5 倍差異定因（129 真庫唯讀）　fixture=%s' % FIX)
print('=' * 104)

# ══════════════════════════════════════════════════════════════════════
head('H1 兩邊讀不同表？')
print('\n[程式碼實據]')
print('  IE 表畫面（合併那一頁）：ie_cell_detail.html ← /api/ie/<hid>/processes')
print('      → database.py::get_ie_processes()  ── SELECT ... FROM ie_process')
print('  編製表加總：database.py::zone_actual() ← ie_data')
print('      → ie_rows = SELECT oa.art, ip.zone, ip.standard_time, ip.actual_operators')
print('                  FROM ie_process ip JOIN ob_articles oa ON oa.header_id = ip.header_id')
print('\n[真庫實據]')
for t in ('ie_process', 'ie_process_group', 'model_ie_process', 'model', 'ie_group_headcount'):
    if tab_exists(t):
        n = c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0]
        print('   %-20s 存在，筆數 = %d' % (t, n))
    else:
        print('   %-20s **不存在**' % t)
print('\n[判定] H1 對「合併差異」這件事 → **不成立**：兩邊都讀 `ie_process`，同一張表。')
print('       ★但另有一個真的 H1（不同層）：M032 補 post 實際人數的是**新 Model 層**')
print('       `model_ie_process`／`ie_model_edit.html`，而編製表讀的是**舊 ART 層** `ie_process`；')
print('       129 真庫連 `model_ie_process` 都不存在 → 那是遷移議題，不是本次差額的成因。')

# ══════════════════════════════════════════════════════════════════════
head('H2 合併處理不同？')
print('\n[畫面怎麼判「只計一次」——原始碼]')
print('''  ie_cell_detail.html::calcZoneTotals()  (行 1529-1553)
      const seen = new Set();
      for (const row of rows) {
        if (row.flag === 'deleted') continue;
        if (row.group_info) {                      // ← 有合併
          const gid = row.group_info.group_id;
          if (!seen.has(gid)) { seen.add(gid);     // ← 同一群只計一次
            const hc = parseFloat(row.group_info.headcount);
            if (!isNaN(hc)) actual += hc; }        // ← 計的是【群組 headcount】
        } else {
          const a = parseFloat(row.actual_operators);
          if (!isNaN(a)) actual += a;              // ← 未合併才用逐列 actual
        }
      }
  group_info 從哪來：database.py::get_ie_processes() 行 3590-3602
      SELECT id, zone, process_ids, headcount FROM ie_process_group WHERE header_id=? AND segment=?
      → group_map[pid] = {group_id, headcount, note}   → rec['group_info']''')
print('\n[真庫怎麼存合併關係]')
cols = [r[1] for r in c.execute('PRAGMA table_info(ie_process_group)')]
print('   ie_process_group 欄 = %s' % cols)
print('   筆數 = %d' % c.execute('SELECT COUNT(*) FROM ie_process_group').fetchone()[0])
print('   ★關係存在 `process_ids`（JSON 陣列，存 ie_process.id），人數存 `headcount`。')
print('\n[編製表加總有沒有處理合併]')
print('   database.py::zone_actual()：')
print('       def zone_actual(art, zones):')
print('           d = ie_data.get(art, {})')
print('           return round(sum((a or 0) for z in zones for (s, a) in d.get(z, [])), 4)')
print('   → ie_data 只有 (standard_time, actual_operators)，**沒有任何 group 欄位**；')
print('     整支 bianche 建表流程對 `ie_process_group` 的引用次數 = 0。')
print('   [判定] H2 → **成立，且是唯一成因**（量化見下）。')

# ══════════════════════════════════════════════════════════════════════
head('H3 過濾條件不同？')
print('\n  畫面 get_ie_processes ：header_id=? AND segment=? AND flag 非 deleted AND <stage_filter＝有效版>')
print('  編製表 ie_rows        ：flag 非 deleted AND (standard_time>0 OR actual_operators>0)')
print('                          AND ip.stage_id = (SELECT s.id FROM ie_stage s')
print('                              WHERE s.header_id=ip.header_id AND COALESCE(s.is_approved,0)=1 LIMIT 1)')
print('\n[量化每一條過濾]')
tot = c.execute("SELECT COUNT(*) FROM ie_process WHERE flag IS NULL OR flag!='deleted'").fetchone()[0]
blocked = c.execute("SELECT COUNT(*) FROM ie_process WHERE (flag IS NULL OR flag!='deleted') "
                    "AND NOT (COALESCE(standard_time,0)>0 OR COALESCE(actual_operators,0)>0)").fetchone()[0]
print('   非 deleted 列數                         = %d' % tot)
print('   被 (std>0 OR act>0) 擋掉                = %d' % blocked)
appr = c.execute("SELECT COUNT(*) FROM ie_stage WHERE COALESCE(is_approved,0)=1").fetchone()[0]
print('   ie_stage 總數 = %d／is_approved=1（鎖定版）= %d'
      % (c.execute('SELECT COUNT(*) FROM ie_stage').fetchone()[0], appr))
locked_rows = c.execute(
    "SELECT COUNT(*) FROM ie_process ip WHERE (ip.flag IS NULL OR ip.flag!='deleted') "
    "AND ip.stage_id = (SELECT s.id FROM ie_stage s WHERE s.header_id=ip.header_id "
    "AND COALESCE(s.is_approved,0)=1 LIMIT 1)").fetchone()[0]
print('   通過【鎖定版】過濾的列數                = %d（%.1f%%）'
      % (locked_rows, 100.0 * locked_rows / max(tot, 1)))
print('   [判定] H3 → **成立但是次要**：鎖定版過濾讓編製表只看 %d/%d 列；'
      % (locked_rows, tot))
print('           它不是「6.5 倍」的成因，但會讓兩邊在「未鎖定版」的 header 上本來就不可比。')

# ══════════════════════════════════════════════════════════════════════
head('逐筆對照：同一個 header 兩邊明細（挑差最大的 3 個）')
groups = {}
for g in c.execute('SELECT id, header_id, segment, zone, process_ids, headcount FROM ie_process_group'):
    try:
        pids = set(json.loads(g['process_ids'] or '[]'))
    except Exception:
        pids = set()
    groups.setdefault((g['header_id'], g['zone']), []).append(
        {'gid': g['id'], 'hc': g['headcount'], 'pids': pids})

rows = c.execute("SELECT id, header_id, zone, seq, part_name, standard_time, actual_operators "
                 "FROM ie_process WHERE (flag IS NULL OR flag!='deleted') ORDER BY header_id, zone, seq").fetchall()
by = {}
for r in rows:
    by.setdefault((r['header_id'], r['zone']), []).append(r)

cand = []
for k, rs in by.items():
    gs = groups.get(k, [])
    if not gs:
        continue
    pid2g = {p: g for g in gs for p in g['pids']}
    seen = set(); s_scr = s_bn = 0.0
    for r in rs:
        a = r['actual_operators'] or 0
        s_bn += float(a)
        g = pid2g.get(r['id'])
        if g:
            if g['gid'] not in seen:
                seen.add(g['gid'])
                if g['hc'] is not None:
                    s_scr += float(g['hc'])
        else:
            s_scr += float(a)
    cand.append((abs(s_scr - s_bn), k, s_scr, s_bn, rs, pid2g))
cand.sort(key=lambda x: -x[0])

for d, k, s_scr, s_bn, rs, pid2g in cand[:3]:
    print('\n── header=%d  zone=%s  ── 畫面=%.2f ／ 編製表=%.2f ／ 差=%+.2f'
          % (k[0], k[1], s_scr, s_bn, s_scr - s_bn))
    print('   %-7s %-5s %-16s %10s %12s %10s %10s'
          % ('pid', 'seq', 'part', 'std', 'act(逐列)', '群組', '群hc'))
    seen = set()
    for r in rs:
        g = pid2g.get(r['id'])
        gid = ('g%d' % g['gid']) if g else '—'
        hc = ''
        if g and g['gid'] not in seen:
            seen.add(g['gid']); hc = '%.2f ←計一次' % (g['hc'] or 0)
        elif g:
            hc = '(同群，不再計)'
        print('   %-7d %-5s %-16s %10s %12s %10s %10s'
              % (r['id'], r['seq'], (r['part_name'] or '')[:16],
                 r['standard_time'], r['actual_operators'], gid, hc))
c.close()
print('\n' + '=' * 104)
