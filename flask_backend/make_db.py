# -*- coding: utf-8 -*-
"""make_db.py -- 129 安裝時建一個全新、乾淨的庫:只有一個 admin 帳號,沒有任何測試帳號、沒有任何型體。

密碼只從環境變數 SMARTPN_ADMIN_PW 讀,讀完立刻從環境移除。2026-10-08 Jim 裁定:安裝程式給的是固定的初始密碼,
所以這個 admin 建立時一律 must_change_password=1 —— 第一次登入強制改密碼,改完初始密碼即失效(且列入禁用清單,不能再設回去)。
印出的訊息一律 ASCII(129 是 cp950 主控台)。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    pw = os.environ.pop('SMARTPN_ADMIN_PW', None)
    if not pw:
        print('no admin password supplied')
        return 2
    import database as db
    # 唯一例外:安裝程式內建的初始密碼(它在禁用清單裡,新密碼不得再設成它;但建帳號當下要放行,因為建完立刻 must_change_password=1)
    bad = None if pw == 'abcd.1234' else db.pw_problem(pw, 'admin')
    if bad:
        print('password rejected: %s' % bad)
        return 2
    path = db.DB_PATH
    if os.path.exists(path) and os.path.getsize(path) > 0:
        print('refusing to touch an existing database: %s' % path)
        return 3
    db.init_db()
    c = db.get_conn()
    try:
        if c.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0] != 0:
            print('database is not empty (users already exist)')
            return 3
        c.execute("INSERT INTO sys_users (username, display_name, role, password_hash, active, must_change_password, created_by, updated_at)"
                  " VALUES ('admin', ?, 'admin', ?, 1, 1, 'installer', datetime('now'))", ('管理員', db._hash_pw(pw)))
        db.log_account('installer', 'installer', 'create', 'admin', 'admin', '安裝時建立第一個管理員', c)
        c.commit()
        n_users = c.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0]
        n_models = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
        n_hdr = c.execute('SELECT COUNT(*) FROM ob_header').fetchone()[0]
        n_pwtxt = c.execute("SELECT COUNT(*) FROM sys_users WHERE password_hash NOT LIKE 'pbkdf2$%'").fetchone()[0]
    finally:
        c.close()
    if n_users != 1 or n_models != 0 or n_hdr != 0 or n_pwtxt != 0:
        print('unexpected database content: users=%d models=%d headers=%d' % (n_users, n_models, n_hdr))
        return 3
    import db_identity
    kind = db_identity.current_kind(path)
    print('database created: users=1 (admin only), models=0, identity=%s' % kind)
    return 0


if __name__ == '__main__':
    sys.exit(main())
