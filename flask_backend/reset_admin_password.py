# -*- coding: utf-8 -*-
"""reset_admin_password.py —— admin 忘記密碼的緊急程序(規格書修正單_20261007_帳號管理 條 10:admin 忘記密碼由安裝程序處理)。

只能在【裝著這個系統的那台電腦】上,由 Jim(或他指定的安裝人員)親手跑;系統畫面上沒有任何入口能重設 admin 的密碼。
做的事:① 先把整個資料庫備份一份(本機 + 共享)→ ② 你當場輸入新密碼兩次(不顯示、不存任何檔案)→ ③ 換掉 admin 的密碼
        → ④ 寫一筆帳號操作記錄(誰:安裝程序;對誰:admin)。
用法(在 flask_backend 資料夾):   python reset_admin_password.py
指定資料庫(演練用):             set ATLAS_DB=…\\xxx.db & python reset_admin_password.py
"""
import getpass
import os
import sqlite3
import sys
from datetime import datetime

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import database as db   # noqa: E402


def main():
    path = db.DB_PATH
    print('資料庫:%s' % path)
    if not os.path.isfile(path):
        print('[X] 找不到資料庫,什麼都沒動')
        return 2
    conn = sqlite3.connect(path)
    row = conn.execute("SELECT id, username FROM sys_users WHERE role='admin' AND locked=0 ORDER BY id").fetchall()
    conn.close()
    if len(row) > 1:
        # 舊系統遷移之後會有第二個 admin 角色帳號(jim):緊急重設的對象仍是安裝時建的那個帳號名 `admin`(2026-10-09)
        row = [r for r in row if r[1] == 'admin'] or row
    if len(row) != 1:
        print('[X] 庫裡的 admin 帳號有 %d 個(應該剛好 1 個,或其中有一個叫 admin),請找中樞處理,什麼都沒動' % len(row))
        return 2
    uid, uname = row[0]
    pw = os.environ.get('ATLAS_ADMIN_NEW_PW')      # 只給自動演練用;現場一律當場輸入
    if pw is None:
        pw = getpass.getpass('請輸入 admin(%s)的新密碼(至少 8 個字元,輸入時不會顯示): ' % uname)
        pw2 = getpass.getpass('再輸入一次: ')
        if pw != pw2:
            print('[X] 兩次輸入不一樣,什麼都沒動')
            return 2
    bad = db.pw_problem(pw, uname)
    if bad:
        print('[X] %s,什麼都沒動' % bad)
        return 2
    # ① 先備份
    bdir = os.path.join(os.path.dirname(path), 'backup')
    os.makedirs(bdir, exist_ok=True)
    dest = os.path.join(bdir, 'admin密碼緊急重設前_%s.db' % datetime.now().strftime('%Y%m%d_%H%M%S'))
    s = sqlite3.connect(path)
    d = sqlite3.connect(dest)
    s.backup(d)
    d.close()
    s.close()
    print('已先備份:%s' % dest)
    try:
        import share_backup
        print(share_backup.copy_update(dest, 'admin密碼緊急重設'))
    except Exception as e:
        print('共享備份沒做(%s),本機那份已備' % e)
    # ② ③ ④ 換密碼 + 記錄
    c = db.get_conn()
    try:
        c.execute("UPDATE sys_users SET password_hash=?, must_change_password=0, active=1, updated_at=datetime('now') WHERE id=?", (db._hash_pw(pw), uid))
        db.log_account('安裝程序', 'installer', 'admin_password_emergency_reset', uname, 'admin', '忘記密碼的緊急重設(在機器上親手執行)', c)
        c.commit()
    finally:
        c.close()
    print('[OK] admin 的密碼已換成你剛輸入的。請馬上用新密碼登入確認。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
