# -*- coding: utf-8 -*-
"""往來 041 第二項第 3 點:5140 現用庫唯讀量指派與帳號、版本核准分佈(immutable 開)。"""
import sqlite3
import sys
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DB = r'D:\smartpn-station\station.db'
c = sqlite3.connect('file:///' + urllib.parse.quote(DB.replace('\\', '/'), safe='/:') + '?mode=ro&immutable=1', uri=True)
c.row_factory = sqlite3.Row
ac = [r[1] for r in c.execute('pragma table_info(ie_assignments)')]
print('ie_assignments 欄', ac)
uc = [r[1] for r in c.execute('pragma table_info(sys_users)')]
print('users 欄', uc)
print('users 依角色', [tuple(r) for r in c.execute('select role, count(*) from sys_users group by role')])
ucol = [x for x in ac if 'user' in x][0]
key = 'id' if ucol.endswith('_id') else 'username'
q = 'select count(*) from ie_assignments a left join sys_users u on u.%s=a.%s where u.%s is null' % (key, ucol, key)
print('指派對不到帳號的筆數', c.execute(q).fetchone()[0], '/', c.execute('select count(*) from ie_assignments').fetchone()[0])
print('指派到的帳號(前 10)', [tuple(r) for r in c.execute(
    'select a.%s, u.role, count(*) from ie_assignments a left join sys_users u on u.%s=a.%s group by 1,2 order by 3 desc limit 10'
    % (ucol, key, ucol))])
print('model_ie_stage is_approved', [tuple(r) for r in c.execute('select is_approved, count(*) from model_ie_stage group by 1')])
print('ie_review 狀態', [tuple(r) for r in c.execute('select status, count(*) from ie_review group by 1')] if
      c.execute("select 1 from sqlite_master where name='ie_review'").fetchone() else '沒有 ie_review 表')
print('有版本的 Model 數', c.execute('select count(distinct model_id) from model_ie_stage').fetchone()[0])
print('有 ART 的 Model 數', c.execute("select count(distinct model_id) from ob_articles where model_id is not null and trim(coalesce(art,''))<>''").fetchone()[0])
