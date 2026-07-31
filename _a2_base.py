# -*- coding: utf-8 -*-
"""_a2_base.py — A2 實驗基材（隔離複本；**絕不碰 recon 本尊**）。

＝ `_a82_mksub.py` 那兩步（`init_db()` 補 `interlock_cut` ＋ `ie_stage.is_approved=1`）
　＋ **`migrate.apply_all()`**（recon 快照建立於 M022 之前 → 沒有 `model` 表、
　　`ob_articles` 沒有 `model_id`；不套 migration，合併鍵的第一成分根本不存在）。

★走的都是**產品自己的路徑**（`init_db` / `migrate.apply_all`），不手改 schema——
　手改的 schema 只證明「我造得出這個形狀」，證不出「產品跑得起來」。

用法：python _a2_base.py <來源複本> <輸出基材>
"""
import io
import os
import shutil
import sqlite3
import sys

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

src, dst = sys.argv[1], sys.argv[2]
assert os.path.abspath(src) != os.path.abspath(dst), '來源與目的不可同一檔'
assert 'real_db_for_recon' not in os.path.abspath(dst), '★拒絕寫進 recon 目錄（本尊禁寫）'
shutil.copyfile(src, dst)
for suf in ('-shm', '-wal'):
    try:
        os.remove(dst + suf)
    except OSError:
        pass

os.environ['ATLAS_DB'] = dst
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import database as db          # noqa: E402
import migrate                 # noqa: E402


def has_col(path, table, col):
    c = sqlite3.connect(path)
    try:
        return col in [x[1] for x in c.execute('PRAGMA table_info(%s)' % table)]
    finally:
        c.close()


def has_table(path, table):
    c = sqlite3.connect(path)
    try:
        return c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name=?",
                         (table,)).fetchone()[0] > 0
    finally:
        c.close()


print('① init_db 前：ie_process.interlock_cut=%s  model 表=%s  ob_articles.model_id=%s'
      % (has_col(dst, 'ie_process', 'interlock_cut'), has_table(dst, 'model'),
         has_col(dst, 'ob_articles', 'model_id')))
db.init_db()
conn = sqlite3.connect(dst)
migrate.apply_all(conn, verbose=False)
conn.commit()
print('② 套完 init_db + migrate.apply_all：ie_process.interlock_cut=%s  model 表=%s  ob_articles.model_id=%s'
      % (has_col(dst, 'ie_process', 'interlock_cut'), has_table(dst, 'model'),
         has_col(dst, 'ob_articles', 'model_id')))

conn.row_factory = sqlite3.Row
before = conn.execute('SELECT COUNT(*) n, SUM(COALESCE(is_approved,0)) a FROM ie_stage').fetchone()
conn.execute('UPDATE ie_stage SET is_approved=1')
conn.commit()
after = conn.execute('SELECT COUNT(*) n, SUM(COALESCE(is_approved,0)) a FROM ie_stage').fetchone()
print('③ ie_stage 核可：%s 列 / 已核可 %s → %s 列 / 已核可 %s' % (before['n'], before['a'], after['n'], after['a']))
assert after['n'] == before['n'], '列數不可變（只改旗標）'
print('④ ie_process 列數（不可變）= %s；ds04_orders 未刪 = %s'
      % (conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0],
         conn.execute('SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0').fetchone()[0]))
conn.close()
print('基材已產出 = %s' % dst)
