# -*- coding: utf-8 -*-
"""clear_for_reimport.py —— 「把新系統當做空」:清空業務資料,保留結構與系統設定(工單 20261012 清空重匯與129上線 第二項 2;Jim 2026-10-12 13:15)。

  ★清掉前必須已有整庫備份(dev_backup.py 匯入前_…,整體性 ok、共享夾雜湊相同);本程式在 --apply 時檢查 15 分鐘內有「匯入前」備份才動手。
  保留(不動,逐表驗列數前後相同):schema_migrations(結構版本)、machine_type / lookup_viet_zh / equipment_types(種子表,與全新庫逐列相同)、
        app_settings(備份設定)、db_identity(庫身分)、activity_log / system_log(稽核日誌,只追加不清)。
  清空:其餘所有表(Model / ART / header / IE 本體 / 群組 / 實際人數 / 版本 / 指派 / 編製表 / 帳號 …)。帳號由匯入重建,之後依 Jim 2026-10-07 帳號鏈整理。
  清空後把被清表的 AUTOINCREMENT 序號歸零(sqlite_sequence),讓同一份來源重匯的結果逐格相同(含 id)。
  不刪表、不改結構;單一交易,任一表清完不是 0 ⇒ 例外 ⇒ 整批回滾。
用法: python clear_for_reimport.py --db <庫> [--apply]   (沒有 --apply 只在複本上演練並印列數)"""
import argparse
import glob
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
KEEP = ('schema_migrations', 'machine_type', 'lookup_viet_zh', 'equipment_types', 'app_settings', 'db_identity', 'activity_log', 'system_log')
ap = argparse.ArgumentParser()
ap.add_argument('--db', required=True)
ap.add_argument('--apply', action='store_true')
ap.add_argument('--backup-glob', default=r'D:\smartpn-station\backup\開發站動工前\*匯入前*.db')
ap.add_argument('--out', default='')
a = ap.parse_args()
if a.apply:
    bks = [p for p in glob.glob(a.backup_glob) if time.time() - os.path.getmtime(p) < 900]
    assert bks, '找不到 15 分鐘內的「匯入前」整庫備份,不清空'
    path = a.db
else:
    path = os.path.join(tempfile.mkdtemp(prefix='clear_'), 'c.db')
    shutil.copyfile(a.db, path)
c = sqlite3.connect(path, timeout=30)
c.execute('PRAGMA foreign_keys=OFF')
tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by 1")]
before = {t: c.execute('select count(*) from "%s"' % t).fetchone()[0] for t in tabs}
res = {'db': a.db, 'apply': a.apply, 'tables': len(tabs), 'before': before, 'cleared': [], 'kept': {}}
try:
    c.execute('BEGIN')
    for t in tabs:
        if t in KEEP:
            continue
        c.execute('DELETE FROM "%s"' % t)
        res['cleared'].append(t)
    seq_tabs = [r[0] for r in c.execute("select name from sqlite_master where name='sqlite_sequence'")]
    if seq_tabs:
        for t in res['cleared']:
            c.execute('DELETE FROM sqlite_sequence WHERE name=?', (t,))
    after = {t: c.execute('select count(*) from "%s"' % t).fetchone()[0] for t in tabs}
    bad = [t for t in res['cleared'] if after[t] != 0]
    assert not bad, ('清完不是 0 列', bad)
    for t in KEEP:
        if t in tabs:
            assert after[t] == before[t], ('保留的表列數變了', t, before[t], after[t])
            res['kept'][t] = after[t]
    res['after'] = after
    c.commit()
except BaseException:
    c.rollback()
    c.close()
    raise
c.close()
res['rows_before'] = sum(before.values())
res['rows_after'] = sum(res['after'].values())
if a.out:
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('庫 %s%s:%d 張表;清空 %d 張(%d 列 → 0);保留 %d 張 %s' % (a.db, '' if a.apply else '(複本演練)', len(tabs), len(res['cleared']),
      sum(before[t] for t in res['cleared']), len(res['kept']), json.dumps(res['kept'], ensure_ascii=False)))
