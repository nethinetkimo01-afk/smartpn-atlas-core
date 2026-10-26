# -*- coding: utf-8 -*-
"""往來 052 第 71 筆:唯讀實查 5140 station.db —— 只印「admin / manager / editor / viewer 這四個名字在不在、角色是什麼」與總列數,
不印其他帳號名、不讀密碼欄。用法:python tools\\_052_fact9.py"""
import datetime
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DB = r'D:\smartpn-station\station.db'
con = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
cols = [r[1] for r in con.execute('PRAGMA table_info(sys_users)')]
role = 'role' if 'role' in cols else None
name = 'username' if 'username' in cols else cols[1]
print('實查時間 %s;庫 %s(mtime %s;mode=ro)' % (datetime.datetime.now().isoformat(timespec='seconds'), DB,
      datetime.datetime.fromtimestamp(os.path.getmtime(DB)).isoformat(timespec='seconds')))
print('sys_users 總列數 %d' % con.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0])
for n in ('admin', 'manager', 'editor', 'viewer'):
    rows = con.execute('SELECT %s FROM sys_users WHERE %s=?' % (role or "''", name), (n,)).fetchall()
    print('帳號名 %s:%s' % (n, ('在,角色 ' + '、'.join(str(r[0]) for r in rows)) if rows else '不在'))
