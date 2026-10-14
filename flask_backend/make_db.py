# -*- coding: utf-8 -*-
"""make_db.py -- 129 安裝時建一個全新、乾淨的庫:**沒有任何帳號**、沒有測試資料、沒有任何型體。

★2026-10-14 中樞裁示(C1 矛盾結案,帳號管理條 6 勝:密碼「不得寫進任何檔案或程式碼」):安裝不建 admin、不帶任何預設密碼,
原始碼裡也不再有任何初始密碼字面值。上線時由 Jim 把帶有 jim 帳號的庫搬進來(搬庫),用現有 jim 帳號當場設定密碼
(搬進來的帳號第一次登入一律強制改密碼)。所以這支只建空結構,不讀環境變數、不收任何密碼。
印出的訊息一律 ASCII(129 是 cp950 主控台)。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    import database as db
    path = db.DB_PATH
    if os.path.exists(path) and os.path.getsize(path) > 0:
        print('refusing to touch an existing database: %s' % path)
        return 3
    db.init_db()
    c = db.get_conn()
    try:
        n_users = c.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0]
        n_models = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
        n_hdr = c.execute('SELECT COUNT(*) FROM ob_header').fetchone()[0]
    finally:
        c.close()
    if n_users != 0 or n_models != 0 or n_hdr != 0:
        print('unexpected database content: users=%d models=%d headers=%d' % (n_users, n_models, n_hdr))
        return 3
    import db_identity
    kind = db_identity.current_kind(path)
    print('database created: users=0 (no account, no default password), models=0, identity=%s' % kind)
    return 0


if __name__ == '__main__':
    sys.exit(main())
