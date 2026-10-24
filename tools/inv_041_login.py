# -*- coding: utf-8 -*-
"""往來 041 第二項第 3 點:10-12 清空重匯之後誰登入過、誰被指派、誰送過審(5140 現用庫唯讀,immutable)。只印角色與筆數,不印帳號名。"""
import sqlite3
import sys
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DB = r'D:\smartpn-station\station.db'
c = sqlite3.connect('file:///' + urllib.parse.quote(DB.replace('\\', '/'), safe='/:') + '?mode=ro&immutable=1', uri=True)
print('10-12 之後登入成功,依角色', [tuple(r) for r in c.execute(
    "select actor_role, count(*), max(at) from activity_log where category='login' and action='登入' and at>='2026-10-12' group by 1")])
print('被指派的 editor 帳號裡,10-12 之後登入過的', c.execute(
    "select count(distinct u.id) from ie_assignments a join sys_users u on u.id=a.user_id "
    "join activity_log l on l.actor=u.username and l.category='login' and l.action='登入' and l.at>='2026-10-12'").fetchone()[0],
    '/ 被指派帳號', c.execute('select count(distinct user_id) from ie_assignments').fetchone()[0])
print('被指派帳號 must_change_password 分佈', [tuple(r) for r in c.execute(
    'select u.must_change_password, count(distinct u.id) from ie_assignments a join sys_users u on u.id=a.user_id group by 1')])
print('10-12 之後送審 / 核准紀錄', [tuple(r) for r in c.execute(
    "select action, result, count(*) from activity_log where category='review' and at>='2026-10-12' group by 1,2")])
print('ie_assignments 指派時間範圍', c.execute('select min(assigned_at), max(assigned_at) from ie_assignments').fetchone())
