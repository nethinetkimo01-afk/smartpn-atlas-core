# -*- coding: utf-8 -*-
"""往來 034 第四項(一次性,唯讀):5140 station.db 各角色帳號數。只印角色與筆數,不印帳號名、不碰密碼欄。"""
import os
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DB = r'D:\smartpn-station\station.db'
con = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True)
cols = [r[1] for r in con.execute('PRAGMA table_info(sys_users)')]
print('sys_users 欄:', [c for c in cols if 'pass' not in c.lower() and 'pw' not in c.lower()])
rc = 'role' if 'role' in cols else None
print('總列數', con.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0])
if rc:
    for role, n in con.execute('SELECT %s, COUNT(*) FROM sys_users GROUP BY %s ORDER BY %s' % (rc, rc, rc)):
        print('角色', role, n)
    print('admin 這個帳號名在不在:', con.execute("SELECT COUNT(*) FROM sys_users WHERE username='admin'").fetchone()[0] if 'username' in cols else '沒有 username 欄')
print('量測', time.strftime('%Y-%m-%d %H:%M:%S'), 'mtime', time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(DB))))
