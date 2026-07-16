# -*- coding: utf-8 -*-
"""test_b3_group_headcount.py — B3-3：合併人數分格（版本×ART×EOLR）真測。

要驗的事：
  1. 建群組 → 合併人數同步落格到 ie_group_headcount(group_id, eolr)，與實際人數並行
  2. 改人數 → 格跟著改（不是只改舊欄）
  3. 每（group, eolr）≤1 列（UNIQUE 結構保證，但仍真查）
  4. 只加不改：ie_process_group.headcount 舊欄照常有值（對帳/回得去）
  5. 刪群組 → 格跟著清（ON DELETE CASCADE 真的有效，不留孤兒格）
  6. EOLR 取自 header；取不到 eolr → 不寫格但主流程不失敗（不猜座標）

全程合成資料 + 隔離副本，不碰真庫。
"""
import io
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, BE)
R = []


def rec(name, ok, got='', want=''):
    R.append((name, ok))
    line = '  %s %s' % ('✅' if ok else '❌', name)
    if got != '' or want != '':
        line += ' — 實得 %s' % got + (' / 應為 %s' % want if want != '' else '')
    print(line, flush=True)


def main():
    tmp = tempfile.mkdtemp(prefix='b3g_')
    db = os.path.join(tmp, 'atlas.db')
    os.environ['ATLAS_DB'] = db
    import database as D
    D.DB_PATH = db
    D.init_db()

    print('=' * 70)
    print('B3-3 合併人數分格（版本×ART×EOLR）真測')
    print('=' * 70)
    print('隔離副本：%s' % db)

    now = datetime.now().isoformat()
    conn = sqlite3.connect(db)
    # 兩個 header：H1 eolr=120、H2 eolr=60、H3 沒有 eolr（測不猜座標）
    for hid, eolr in ((1, 120), (2, 60)):
        conn.execute('INSERT INTO ob_header (id, model_name, eolr, run, created_at, updated_at)'
                     ' VALUES (?,?,?,?,?,?)', (hid, 'B3G MODEL %d' % hid, eolr, 1, now, now))
    pids = {}
    for hid in (1, 2):
        for i in range(3):
            conn.execute(
                'INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name, tct,'
                ' actual_operators) VALUES (?,?,?,?,?,?,?,?)',
                (hid, 'ARTG%d' % hid, 'stitching', 'Z1', i, 'p%d' % i, 1.0, 1.5))
        pids[hid] = [r[0] for r in conn.execute(
            'SELECT id FROM ie_process WHERE header_id=? ORDER BY id', (hid,))]
    conn.commit()
    conn.close()

    # ── 1. 建群組 → 落格 ────────────────────────────────────────────────
    print('\n【1】建群組 → 合併人數同步落格')
    r1 = D.save_ie_process_group(1, 'stitching', 'Z1', None, pids[1][:2], 2.5, 'B3G')
    r2 = D.save_ie_process_group(2, 'stitching', 'Z1', None, pids[2][:2], 1.5, 'B3G')
    rec('建群組成功', r1.get('ok') and r2.get('ok'), '%s / %s' % (r1.get('ok'), r2.get('ok')))

    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    cells = conn.execute('SELECT g.header_id, c.eolr, c.headcount FROM ie_group_headcount c '
                         'JOIN ie_process_group g ON g.id = c.group_id ORDER BY g.header_id').fetchall()
    got = {(r['header_id'], r['eolr']): r['headcount'] for r in cells}
    rec('落格到正確的 EOLR 格（EOLR 取自 header，非用猜的）',
        got == {(1, 120): 2.5, (2, 60): 1.5}, str(got), "{(1,120):2.5, (2,60):1.5}")

    # ── 2. 只加不改 ────────────────────────────────────────────────────
    print('\n【2】只加不改：舊欄保留（才有東西對帳、才回得去）')
    old = conn.execute('SELECT header_id, headcount FROM ie_process_group ORDER BY header_id').fetchall()
    rec('ie_process_group.headcount 舊欄照常有值',
        [tuple(r) for r in old] == [(1, 2.5), (2, 1.5)], str([tuple(r) for r in old]))

    # ── 3. 改人數 → 格跟著改 ───────────────────────────────────────────
    print('\n【3】改人數 → 格跟著改（不是只改舊欄）')
    gid1 = conn.execute('SELECT id FROM ie_process_group WHERE header_id=1').fetchone()['id']
    conn.close()
    D.update_ie_process_group(gid1, 4.0)
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    cell = conn.execute('SELECT eolr, headcount FROM ie_group_headcount WHERE group_id=?',
                        (gid1,)).fetchone()
    oldv = conn.execute('SELECT headcount FROM ie_process_group WHERE id=?', (gid1,)).fetchone()[0]
    rec('格跟著改', cell and cell['headcount'] == 4.0, repr(cell['headcount'] if cell else None), '4.0')
    rec('舊欄也改（兩邊一致，不會安靜地對不起來）', oldv == 4.0, repr(oldv), '4.0')

    # ── 4. 每（group, eolr）≤1 列 ──────────────────────────────────────
    print('\n【4】每（group, eolr）≤ 1 列')
    D.update_ie_process_group(gid1, 5.0)      # 再改一次，不該長出第二列
    conn.close()
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    n = conn.execute('SELECT COUNT(*) FROM ie_group_headcount WHERE group_id=?', (gid1,)).fetchone()[0]
    dup = conn.execute('SELECT COUNT(*) FROM (SELECT group_id, eolr FROM ie_group_headcount '
                       'GROUP BY group_id, eolr HAVING COUNT(*)>1)').fetchone()[0]
    rec('重複改人數不會長出第二列（UPSERT）', n == 1, '%d 列' % n, '1')
    rec('全表無 (group,eolr) 重複', dup == 0, '%d 組' % dup, '0')

    # ── 5. 刪群組 → 格跟著清 ──────────────────────────────────────────
    print('\n【5】刪群組 → 格跟著清（ON DELETE CASCADE 真的有效）')
    before_cells = conn.execute('SELECT COUNT(*) FROM ie_group_headcount').fetchone()[0]
    conn.close()
    D.delete_ie_process_group(gid1)
    conn = sqlite3.connect(db)
    after_cells = conn.execute('SELECT COUNT(*) FROM ie_group_headcount').fetchone()[0]
    orphan = conn.execute('SELECT COUNT(*) FROM ie_group_headcount c WHERE NOT EXISTS '
                          '(SELECT 1 FROM ie_process_group g WHERE g.id = c.group_id)').fetchone()[0]
    rec('刪群組後格數減少', after_cells == before_cells - 1, '%d → %d' % (before_cells, after_cells))
    rec('無孤兒格（外鍵 CASCADE 真的生效，不是宣告了就算）', orphan == 0, '%d 孤兒' % orphan, '0')

    # ── 6. 取不到 EOLR → 不猜座標 ─────────────────────────────────────
    print('\n【6】取不到 EOLR → 不寫格（不猜座標）')
    # ★原本想建一個「沒有 eolr 的 header」來測，但實測 ob_header.eolr 是 NOT NULL
    #   → 那個狀態**結構上today不可能存在**，測不出來也不該假裝測得出來。
    #   改成直接打 guard 本身：group 查不到對應 header 時必須回 False 且不寫格。
    #   （guard 留著是為了將來 schema 若放寬 NOT NULL，不會安靜地寫錯格。）
    conn.close()
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    before = conn.execute('SELECT COUNT(*) FROM ie_group_headcount').fetchone()[0]
    wrote = D._sync_group_headcount_cell(conn, 999999, 3.0)   # 不存在的 group
    after = conn.execute('SELECT COUNT(*) FROM ie_group_headcount').fetchone()[0]
    conn.close()
    rec('查不到 header 的 group → guard 回 False', wrote is False, repr(wrote), 'False')
    rec('且沒有寫進任何格（不猜座標）', after == before, '%d → %d' % (before, after))
    print('     ℹ ob_header.eolr 是 NOT NULL → 今日不可能有「沒有 eolr 的 header」；'
          'guard 為將來放寬時的防線。')

    shutil.rmtree(tmp, ignore_errors=True)
    npass = sum(1 for _, ok in R if ok)
    print('\n' + '=' * 70)
    print('  B3-3 合併人數分格：%d/%d → %s' % (npass, len(R),
          '✅ ALL GREEN' if npass == len(R) else '❌ FAIL'))
    print('=' * 70)
    return 0 if npass == len(R) else 1


if __name__ == '__main__':
    sys.exit(main())
